//! Varispeed: pitch and timing corrected together, by resampling along the measured speed curve
//! (method: deflutter/correction.py; port of the NumPy original in tests/reference.py).
//!
//! A tape running at r times its speed squeezes r seconds of programme into one second of the file.
//! Output sample m is the input at the position p where the programme time, the integral of r,
//! reaches m. r is piecewise linear through the knots, so its integral is piecewise quadratic and p(m)
//! has a closed form in each segment: every output sample is independent of the others, and the output
//! is computed in parallel chunks.
//!
//! The input at p is a Kaiser-windowed sinc interpolation, normalised to unit gain. Where the audio is
//! sped up (r < 1) the sinc is widened by 1/r, which removes what would fold over Nyquist.

use rayon::prelude::*;
use std::f64::consts::PI;
use std::sync::OnceLock;

pub const ZEROS: usize = 32; // zero crossings of the sinc on each side: flat to about 0.9 Nyquist
pub const BETA: f64 = 10.0; // Kaiser window: images about 100 dB down
const PER: usize = 2048; // table points per zero crossing: linear interpolation is then good to ~1e-7
const CHUNK: usize = 4096; // output frames per parallel task
const REPORT: usize = 1 << 20; // output frames between two progress calls

static KERNEL: OnceLock<Vec<f64>> = OnceLock::new();

/// Modified Bessel function I0, by its power series.
fn bessel_i0(x: f64) -> f64 {
    let (mut sum, mut term, mut k) = (1.0, 1.0, 1.0);
    while term > 1e-17 * sum {
        term *= (x / (2.0 * k)) * (x / (2.0 * k));
        sum += term;
        k += 1.0;
    }
    sum
}

/// sinc(u) * kaiser(u / ZEROS) at u = i / PER for 0 <= u <= ZEROS, and one guard point.
fn kernel() -> Vec<f64> {
    let i0 = bessel_i0(BETA);
    (0..ZEROS * PER + 2)
        .map(|i| {
            let u = i as f64 / PER as f64;
            if i == 0 {
                1.0
            } else if u >= ZEROS as f64 {
                0.0
            } else {
                (PI * u).sin() / (PI * u) * bessel_i0(BETA * (1.0 - (u / ZEROS as f64).powi(2)).sqrt()) / i0
            }
        })
        .collect()
}

/// Resample `x` (interleaved frames of `ch` channels) along a speed curve into `out` (interleaved).
///
/// Knot i sits `knots[i]` samples after input frame `start` (knots increase from 0) and has the speed
/// ratio `ratio[i]` > 0, linear in between. Output frame m is the input at the position where the
/// integral of the ratio from knot 0 reaches m. Input outside `x` is silence. `progress` gets the done
/// fraction about once a million frames and returns false to stop; so does this function if stopped.
pub fn varispeed(
    x: &[f32],
    ch: usize,
    start: i64,
    knots: &[f64],
    ratio: &[f64],
    out: &mut [f32],
    progress: &mut dyn FnMut(f64) -> bool,
) -> bool {
    if ch == 0 || knots.len() < 2 || out.is_empty() {
        return true;
    }
    let table = KERNEL.get_or_init(kernel);
    let n = (x.len() / ch) as i64;
    let last = knots.len() - 2; // the last segment
    let mut tau = vec![0.0; knots.len()]; // programme time at each knot
    for i in 1..knots.len() {
        tau[i] = tau[i - 1] + (knots[i] - knots[i - 1]) * (ratio[i] + ratio[i - 1]) / 2.0;
    }
    let total = out.len() / ch;
    for (bi, block) in out.chunks_mut(REPORT * ch).enumerate() {
        block.par_chunks_mut(CHUNK * ch).enumerate().for_each(|(ci, chunk)| {
            let m0 = bi * REPORT + ci * CHUNK;
            let mut i = tau.partition_point(|&t| t <= m0 as f64).saturating_sub(1).min(last);
            let mut acc = vec![0.0f64; ch];
            for (k, frame) in chunk.chunks_exact_mut(ch).enumerate() {
                let m = (m0 + k) as f64;
                while i < last && tau[i + 1] <= m {
                    i += 1;
                }
                // tau[i] + r0 d + slope d^2 / 2 = m, solved for d in the form that is stable when slope ~ 0
                let (c, r0) = ((m - tau[i]).max(0.0), ratio[i]);
                let slope = (ratio[i + 1] - r0) / (knots[i + 1] - knots[i]);
                let r = (r0 * r0 + 2.0 * slope * c).max(0.0).sqrt(); // the ratio at this output frame
                let p = knots[i] + 2.0 * c / (r0 + r);
                let whole = p.floor();
                let (frac, base) = (p - whole, start + whole as i64);
                let fc = r.min(1.0); // cutoff, as a fraction of Nyquist
                let half = (ZEROS as f64 / fc).ceil() as i64;
                let scale = fc * PER as f64;
                let mut wsum = 0.0;
                acc.fill(0.0);
                for j in 1 - half..=half {
                    let v = (j as f64 - frac).abs() * scale;
                    let q = v as usize;
                    if q >= ZEROS * PER {
                        continue;
                    }
                    let w = table[q] + (table[q + 1] - table[q]) * (v - q as f64);
                    wsum += w;
                    let s = base + j;
                    if s >= 0 && s < n {
                        let s = s as usize * ch;
                        for (a, &v) in acc.iter_mut().zip(&x[s..s + ch]) {
                            *a += w * v as f64;
                        }
                    }
                }
                for (o, a) in frame.iter_mut().zip(&acc) {
                    *o = (a / wsum) as f32;
                }
            }
        });
        if !progress(((bi + 1) * REPORT).min(total) as f64 / total as f64) {
            return false;
        }
    }
    true
}
