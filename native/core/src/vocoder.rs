//! Constant-duration, time-varying pitch correction with a phase vocoder (method: deflutter/correction.py;
//! port of the NumPy original in tests/reference.py).
//!
//! A region is rendered as a software pipeline over blocks of frames: while one thread runs the phase
//! recursion of block i (inherently sequential), the other cores analyse block i+1 (FFTs, phases and
//! everything else that does not depend on the phase state) and synthesise block i-1 (inverse FFTs).
//! Memory is O(block) whatever the region length.

use ndarray::{ArrayView2, ArrayViewMut2};
use num_complex::Complex64;
use rayon::prelude::*;
use realfft::{ComplexToReal, RealFftPlanner, RealToComplex};
use std::f64::consts::TAU;
use std::sync::Arc;

const BLOCK: usize = 64; // frames per pipeline stage
const ONE: Complex64 = Complex64::new(1.0, 0.0);

/// np.rint: round half to even. Adding and subtracting 1.5 * 2^52 rounds exactly in the default FP
/// mode and compiles inline; f64::round_ties_even is a libm call on baseline x86-64 (no SSE4.1).
fn rint(x: f64) -> f64 {
    const MAGIC: f64 = 6755399441055744.0;
    if x.abs() < 4503599627370496.0 {
        (x + MAGIC) - MAGIC
    } else {
        x // already an integer
    }
}

fn wrap(p: f64) -> f64 {
    p - TAU * rint(p / TAU)
}

/// np.interp(x, arange(len(fp)), fp, right=right) for x >= 0.
fn interp(x: f64, fp: &[f64], right: f64) -> f64 {
    let last = fp.len() - 1;
    if x > last as f64 {
        return right;
    }
    let j = x as usize;
    if j == last || j as f64 == x {
        return fp[j];
    }
    (fp[j + 1] - fp[j]) * (x - j as f64) + fp[j]
}

/// One block of frames on its way from analysis to synthesis. Per-bin arrays are [frame][bin], per
/// channel arrays [frame][channel][bin].
struct Block {
    first: usize,          // region index of the first frame
    n: usize,              // frames in the block
    active: Vec<bool>,     // phase-vocoder frame (false: passed through)
    phi: Vec<f64>,         // phase of the channel sum
    mag: Vec<f64>,         // magnitude of the channel sum
    amp: Vec<f64>,         // magnitude of each channel
    rel: Vec<Complex64>,   // phase offset of each channel to the sum, as a unit phasor
    w_out: Vec<f64>,       // corrected instantaneous frequency of each output bin
    base: Vec<f64>,        // input phase at the source bin of each output bin
    pbase: Vec<f64>,       // the same at the source bin of its nearest peak
    own: Vec<u32>,         // nearest peak of each output bin
    peaks: Vec<Vec<u32>>,  // spectral peaks of the remapped magnitude
    onset: Vec<Vec<bool>>, // peaks whose level jumped up (transient: reset to the input phase)
    psi: Vec<f64>,         // output phase, filled by the recursion
    out: Vec<f64>,         // windowed output frames, [frame][channel][sample]
}

struct Region<'a> {
    x: ArrayView2<'a, f32>,
    start: i64,
    r: &'a [f64],
    keep: &'a [f64],
    win: &'a [f64],
    hop: usize,
    rise: f64,
    n_fft: usize,
    nb: usize,
    ch: usize,
    omega: Vec<f64>,
    r2c: Arc<dyn RealToComplex<f64>>,
    c2r: Arc<dyn ComplexToReal<f64>>,
}

impl Region<'_> {
    /// Windowed samples of channel c for the frame starting at sample s (zeros outside x).
    fn read_frame(&self, s: i64, c: usize, buf: &mut [f64]) {
        let len = self.x.nrows() as i64;
        for (n, v) in buf.iter_mut().enumerate() {
            let i = s + n as i64;
            *v = if (0..len).contains(&i) { self.x[[i as usize, c]] as f64 * self.win[n] } else { 0.0 };
        }
    }

    /// Everything that does not depend on the phase state, in parallel over the frames. prev_phi /
    /// prev_mag belong to the frame before the block.
    fn analyze(&self, first: usize, n: usize, prev_phi: &[f64], prev_mag: &[f64]) -> Block {
        let (nb, ch, hop) = (self.nb, self.ch, self.hop as f64);
        let mut b = Block {
            first,
            n,
            active: (first..first + n).map(|g| g > 0 && self.keep[g] != 0.0).collect(),
            phi: vec![0.0; n * nb],
            mag: vec![0.0; n * nb],
            amp: vec![0.0; n * ch * nb],
            rel: vec![ONE; n * ch * nb],
            w_out: vec![0.0; n * nb],
            base: vec![0.0; n * nb],
            pbase: vec![0.0; n * nb],
            own: vec![0; n * nb],
            peaks: vec![Vec::new(); n],
            onset: vec![Vec::new(); n],
            psi: vec![0.0; n * nb],
            out: vec![0.0; n * ch * self.n_fft],
        };
        // unit phasor of z given its magnitude m; np.angle(0) = 0
        let unit = |z: Complex64, m: f64| if m > 0.0 { z / m } else { ONE };

        // FFT of every channel; phase/magnitude of the sum, magnitude and offset of each channel
        b.phi
            .par_chunks_mut(nb)
            .zip(b.mag.par_chunks_mut(nb))
            .zip(b.amp.par_chunks_mut(ch * nb).zip(b.rel.par_chunks_mut(ch * nb)))
            .enumerate()
            .for_each_init(
                || (self.r2c.make_input_vec(), self.r2c.make_scratch_vec(), vec![Complex64::default(); ch * nb]),
                |(buf, scratch, spec), (j, ((phi, mag), (amp, rel)))| {
                    let s = self.start + ((first + j) * self.hop) as i64;
                    for c in 0..ch {
                        self.read_frame(s, c, buf);
                        self.r2c.process_with_scratch(buf, &mut spec[c * nb..(c + 1) * nb], scratch).unwrap();
                    }
                    for k in 0..nb {
                        let mut sum = spec[k];
                        for c in 1..ch {
                            sum += spec[c * nb + k];
                        }
                        // hypot (= np.abs) where the recursion compares magnitudes, plain sqrt elsewhere
                        (phi[k], mag[k]) = (sum.arg(), sum.norm());
                        let us = unit(sum, mag[k]).conj();
                        for c in 0..ch {
                            let z = spec[c * nb + k];
                            amp[c * nb + k] = z.norm_sqr().sqrt();
                            if ch > 1 {
                                rel[c * nb + k] = unit(z, amp[c * nb + k]) * us;
                            }
                        }
                    }
                },
            );

        // remapping, instantaneous frequency, peaks and their neighbourhoods of the active frames
        let Block { active, phi, mag, w_out, base, pbase, own, peaks, onset, .. } = &mut b;
        let (phi, mag, active) = (&*phi, &*mag, &*active);
        w_out
            .par_chunks_mut(nb)
            .zip(base.par_chunks_mut(nb))
            .zip(pbase.par_chunks_mut(nb).zip(own.par_chunks_mut(nb)))
            .zip(peaks.par_iter_mut().zip(onset.par_iter_mut()))
            .enumerate()
            .for_each_init(
                || (vec![0.0; nb], vec![0.0; nb], vec![0usize; nb]),
                |(w_inst, mag_out, qi), (j, (((w_out, base), (pbase, own)), (peaks, onset)))| {
                    if !active[j] {
                        return;
                    }
                    let rm = self.r[first + j];
                    let (ph, mg) = (&phi[j * nb..(j + 1) * nb], &mag[j * nb..(j + 1) * nb]);
                    let (pp, pm) = if j == 0 {
                        (prev_phi, prev_mag)
                    } else {
                        (&phi[(j - 1) * nb..j * nb], &mag[(j - 1) * nb..j * nb])
                    };
                    for k in 0..nb {
                        // instantaneous frequency of every source bin from the phase advance over one hop
                        let w = self.omega[k];
                        w_inst[k] = w + wrap(ph[k] - pp[k] - w * hop) / hop;
                    }
                    for k in 0..nb {
                        let q = k as f64 * rm; // source position of each output bin
                        qi[k] = (rint(q) as usize).min(nb - 1);
                        mag_out[k] = interp(q, mg, 0.0);
                        w_out[k] = interp(q, w_inst, w_inst[nb - 1]) / rm;
                        base[k] = ph[qi[k]];
                    }
                    peaks.extend(
                        (1..nb - 1).filter(|&k| mag_out[k] > mag_out[k - 1] && mag_out[k] >= mag_out[k + 1]).map(|k| k as u32),
                    );
                    onset.extend(peaks.iter().map(|&p| mg[qi[p as usize]] > self.rise * pm[qi[p as usize]]));
                    let mut o = 0; // nearest peak of every bin
                    for k in 0..nb {
                        while o + 1 < peaks.len() && ((peaks[o] + peaks[o + 1]) as f64 / 2.0) < k as f64 {
                            o += 1;
                        }
                        if !peaks.is_empty() {
                            own[k] = o as u32;
                            pbase[k] = base[peaks[o] as usize];
                        }
                    }
                },
            );
        b
    }

    /// The phase recursion, sequential: output phase of every active frame; psi is the running state.
    /// Identity phase locking: only peaks are propagated, the bins around a peak keep their input phase
    /// relation to it, and a peak whose level jumped up resets to the input phase.
    fn recurse(&self, b: &mut Block, psi: &mut [f64]) {
        let (nb, hop) = (self.nb, self.hop as f64);
        let mut psi_pk = Vec::new();
        for j in 0..b.n {
            let row = j * nb..(j + 1) * nb;
            if !b.active[j] {
                psi.copy_from_slice(&b.phi[row]); // outside events: identity, keep the state in sync
                continue;
            }
            let keep = self.keep[b.first + j];
            let (w_out, base, pbase, own) = (&b.w_out[row.clone()], &b.base[row.clone()], &b.pbase[row.clone()], &b.own[row.clone()]);
            let out = &mut b.psi[row];
            let peaks = &b.peaks[j];
            if peaks.is_empty() {
                for k in 0..nb {
                    out[k] = psi[k] + hop * w_out[k];
                }
            } else {
                psi_pk.clear();
                psi_pk.extend(peaks.iter().zip(&b.onset[j]).map(|(&p, &onset)| {
                    let p = p as usize;
                    if onset { base[p] } else { psi[p] + hop * w_out[p] }
                }));
                for k in 0..nb {
                    out[k] = psi_pk[own[k] as usize] + base[k] - pbase[k];
                }
            }
            for k in 0..nb {
                out[k] = base[k] + keep * wrap(out[k] - base[k]);
                psi[k] = wrap(out[k]);
            }
        }
    }

    /// Output frames, in parallel: every channel gets the remapped magnitude, the shared phase trajectory
    /// and its own offset to the sum; passed-through frames are the windowed input.
    fn synthesize(&self, b: &mut Block) {
        let (nb, ch, n_fft) = (self.nb, self.ch, self.n_fft);
        let Block { first, active, amp, rel, psi, out, .. } = b;
        let (first, active, amp, rel, psi) = (*first, &*active, &*amp, &*rel, &*psi);
        out.par_chunks_mut(ch * n_fft).enumerate().for_each_init(
            || (vec![Complex64::default(); ch * nb], self.c2r.make_scratch_vec(), vec![0.0; n_fft]),
            |(spec, scratch, buf), (j, o)| {
                let g = first + j;
                if !active[j] {
                    for c in 0..ch {
                        self.read_frame(self.start + (g * self.hop) as i64, c, buf);
                        for n in 0..n_fft {
                            o[c * n_fft + n] = buf[n] * self.win[n];
                        }
                    }
                    return;
                }
                let rm = self.r[g];
                for k in 0..nb {
                    let q = k as f64 * rm;
                    let qi = (rint(q) as usize).min(nb - 1);
                    let (sin, cos) = psi[j * nb + k].sin_cos();
                    for c in 0..ch {
                        let off = (j * ch + c) * nb;
                        let a = interp(q, &amp[off..off + nb], 0.0);
                        let z = Complex64::new(a * cos, a * sin);
                        spec[c * nb + k] = if ch > 1 { z * rel[off + qi] } else { z };
                    }
                }
                for c in 0..ch {
                    let s = &mut spec[c * nb..(c + 1) * nb];
                    (s[0].im, s[nb - 1].im) = (0.0, 0.0); // ignored by np.fft.irfft too
                    self.c2r.process_with_scratch(s, buf, scratch).unwrap();
                    for n in 0..n_fft {
                        o[c * n_fft + n] = buf[n] / n_fft as f64 * self.win[n];
                    }
                }
            },
        );
    }
}

/// Overlap-add state: the running sums from sample `at` on.
#[derive(Default)]
struct Ola {
    acc: Vec<f64>, // [sample][channel]
    wsum: Vec<f64>,
}

/// Phase-vocoder pitch correction of one region of x [samples, channels].
///
/// Frame m covers x[start + m*hop .. start + m*hop + n_fft] (zeros outside x), n_fft = win.len(); r[m]
/// is its frequency ratio and keep[m] the fraction of the phase-vocoder phase offset kept at that frame
/// (0 = pass it through untouched). rise: magnitude jump that makes a peak a transient (inf = never).
/// The samples with full overlap-add support, [start + n_fft, end - n_fft) within x, are written to
/// `out`, whose first row is sample `out_start`. `progress` gets the done fraction after every block and
/// returns false to cancel; the function then returns false.
#[allow(clippy::too_many_arguments)]
pub fn correct_region(
    x: ArrayView2<f32>,
    start: i64,
    r: &[f64],
    keep: &[f64],
    win: &[f64],
    hop: usize,
    rise: f64,
    mut out: ArrayViewMut2<f32>,
    out_start: i64,
    progress: &mut dyn FnMut(f64) -> bool,
) -> bool {
    let (n_fft, ch, n_frames) = (win.len(), x.ncols(), r.len());
    assert!(keep.len() == n_frames && n_fft % 2 == 0 && hop > 0 && out.ncols() == ch);
    let nb = n_fft / 2 + 1;
    let mut planner = RealFftPlanner::<f64>::new();
    let reg = Region {
        x,
        start,
        r,
        keep,
        win,
        hop,
        rise,
        n_fft,
        nb,
        ch,
        omega: (0..nb).map(|k| TAU * k as f64 / n_fft as f64).collect(),
        r2c: planner.plan_fft_forward(n_fft),
        c2r: planner.plan_fft_inverse(n_fft),
    };
    let (lo, hi) = (out_start, out_start + out.nrows() as i64);
    let out = out.as_slice_mut().expect("out must be C-contiguous");
    let win2: Vec<f64> = win.iter().map(|w| w * w).collect();
    let mut ola = Ola::default();
    let mut overlap_add = |b: &Block, last: bool| {
        // the running sums start at the block's first sample (the carry of the previous blocks)
        let s = start + (b.first * hop) as i64;
        let len = (b.n - 1) * hop + n_fft;
        ola.acc.resize(len * ch, 0.0);
        ola.wsum.resize(len, 0.0);
        for j in 0..b.n {
            for (w, w2) in ola.wsum[j * hop..j * hop + n_fft].iter_mut().zip(&win2) {
                *w += w2;
            }
            for c in 0..ch {
                let frame = &b.out[(j * ch + c) * n_fft..(j * ch + c + 1) * n_fft];
                for (a, v) in ola.acc[j * hop * ch..].iter_mut().skip(c).step_by(ch).zip(frame) {
                    *a += v;
                }
            }
        }
        let done = if last { len } else { b.n * hop }; // samples no later frame reaches
        for i in s.max(lo)..(s + done as i64).min(hi) {
            let (t, o) = ((i - s) as usize, (i - lo) as usize);
            for c in 0..ch {
                out[o * ch + c] = (ola.acc[t * ch + c] / ola.wsum[t].max(1e-9)) as f32;
            }
        }
        ola.acc.drain(..done * ch);
        ola.wsum.drain(..done);
    };

    let blocks = n_frames.div_ceil(BLOCK);
    let size = |i: usize| BLOCK.min(n_frames - i * BLOCK);
    let zeros = vec![0.0; nb];
    let mut cur = (blocks > 0).then(|| reg.analyze(0, size(0), &zeros, &zeros));
    let mut prev: Option<Block> = None;
    let mut psi = vec![0.0; nb];
    for i in 0..blocks {
        let mut b = cur.take().unwrap();
        let last = (b.n - 1) * nb..b.n * nb;
        let (lp, lm) = (b.phi[last.clone()].to_vec(), b.mag[last].to_vec());
        let (_, (next, _)) = rayon::join(
            || reg.recurse(&mut b, &mut psi),
            || {
                rayon::join(
                    || (i + 1 < blocks).then(|| reg.analyze((i + 1) * BLOCK, size(i + 1), &lp, &lm)),
                    || {
                        if let Some(p) = prev.as_mut() {
                            reg.synthesize(p);
                            overlap_add(p, false);
                        }
                    },
                )
            },
        );
        (prev, cur) = (Some(b), next);
        if !progress((i + 1) as f64 / (blocks + 1) as f64) {
            return false;
        }
    }
    if let Some(mut p) = prev {
        reg.synthesize(&mut p);
        overlap_add(&p, true);
    }
    progress(1.0)
}
