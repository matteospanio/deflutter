//! deflutter-core: the DSP kernels of deflutter that do not vectorise in NumPy (tone tracker, phase
//! vocoder, varispeed).
//!
//! Pure Rust, no Python types: the same crate serves the PyO3 bindings (deflutter._native) and the
//! planned Tauri app. The kernels are ports of the NumPy originals kept in tests/reference.py
//! (the tracker down to NumPy's float32 steps), and the Python tests check that they agree.

mod varispeed;
mod vocoder;

pub use varispeed::varispeed;
pub use vocoder::correct_region;

use half::f16;
use ndarray::ArrayView2;

/// Sub-bin offset of a peak from three log-magnitude samples (b is the local maximum).
fn parabolic(a: f32, b: f32, c: f32) -> f32 {
    let d = a - 2.0 * b + c;
    if d < 0.0 {
        0.5 * (a - c) / d
    } else {
        0.0
    }
}

/// np.median of float32 values (the mean of the two middle values is taken in float32).
fn median(v: &mut [f32]) -> f32 {
    v.sort_unstable_by(f32::total_cmp);
    let n = v.len();
    if n % 2 == 1 {
        v[n / 2]
    } else {
        (v[n / 2 - 1] + v[n / 2]) / 2.0
    }
}

/// Follow the tone near `center` frame by frame (see analysis.track for the algorithm).
///
/// db: [frames, bins] in dB, bin k at f_lo + k * df. Returns (f_obs in Hz, NaN where the tone is
/// lost; confidence in dB). `seed` is the starting frame (None: the most confident frame near center).
#[allow(clippy::too_many_arguments)]
pub fn track(
    db: ArrayView2<f16>,
    f_lo: f64,
    df: f64,
    center: f64,
    search_pct: f64,
    step_pct: f64,
    min_conf_db: f64,
    stick_db: f64,
    relock_db: f64,
    seed: Option<usize>,
) -> (Vec<f64>, Vec<f64>) {
    let (n, nb) = db.dim();
    let mut f_obs = vec![f64::NAN; n];
    let mut conf = vec![0.0; n];
    let bin = |f: f64| (f - f_lo) / df; // `as i64` truncates toward zero like Python's int()
    let kc = bin(center) as i64; // search band: +-search_pct, but at least +-8 bins
    let g0 = (bin(center * (1.0 - search_pct / 100.0)) as i64).min(kc - 8).max(1);
    let g1 = (bin(center * (1.0 + search_pct / 100.0)).ceil() as i64).max(kc + 8).min(nb as i64 - 2);
    if g1 - g0 < 4 || n == 0 {
        return (f_obs, conf);
    }
    let step = (((g1 - g0) / 64).max(1)) as usize; // <= ~64 bins are plenty for a noise floor
    let noise: Vec<f32> = (0..n)
        .map(|m| {
            let mut v: Vec<f32> = (g0..=g1).step_by(step).map(|k| db[[m, k as usize]].to_f32()).collect();
            median(&mut v)
        })
        .collect();

    // best peak within +-step_pct of the last estimate (window widened after misses): (conf, f or NaN)
    let peak = |m: usize, est: f64, miss: usize| -> (f64, f64) {
        let half = (est * step_pct / 100.0 * (1 + miss).min(4) as f64).max(4.0 * df);
        let a = (bin(est - half) as i64).max(g0);
        let b = (bin(est + half).ceil() as i64).min(g1);
        if a > b {
            return (0.0, f64::NAN); // the estimate left the search band (NumPy would fail here)
        }
        let (a, b, pos) = (a as usize, b as usize, bin(est));
        let (mut k, mut best) = (a, f64::NEG_INFINITY);
        for i in a..=b {
            let v = db[[m, i]].to_f64() - stick_db * (i as f64 - pos).abs();
            if v > best {
                (k, best) = (i, v);
            }
        }
        let (y0, y1, y2) = (db[[m, k - 1]].to_f32(), db[[m, k]].to_f32(), db[[m, k + 1]].to_f32());
        let c = (y1 - noise[m]) as f64;
        let relock = if miss > 0 { relock_db } else { 0.0 };
        if c >= min_conf_db + relock && a < k && k < b {
            (c, f_lo + (k as f64 + parabolic(y0, y1, y2) as f64) * df)
        } else {
            (c, f64::NAN)
        }
    };

    let half = (center * step_pct / 100.0).max(4.0 * df);
    let a = (bin(center - half) as i64).max(g0) as usize;
    let b = (bin(center + half) as i64).min(g1) as usize;
    let seed = seed.unwrap_or_else(|| {
        let score: Vec<f32> = (0..n)
            .map(|m| (a..=b).map(|k| db[[m, k]].to_f32()).fold(f32::NEG_INFINITY, f32::max) - noise[m])
            .collect();
        (0..n).fold(0, |best, m| if score[m] > score[best] { m } else { best })
    });
    let seed = seed.min(n - 1);
    for frames in [&mut (seed..n) as &mut dyn Iterator<Item = usize>, &mut (0..seed).rev()] {
        let (mut est, mut miss) = (center, 0);
        for m in frames {
            (conf[m], f_obs[m]) = peak(m, est, miss);
            if f_obs[m].is_finite() {
                (est, miss) = (f_obs[m], 0);
            } else {
                miss += 1;
            }
        }
    }
    (f_obs, conf)
}

