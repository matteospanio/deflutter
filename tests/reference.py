"""NumPy reference implementations of the kernels now in Rust (deflutter-core), kept as the parity oracle.

Verbatim copies of analysis.track and of the original (non-streaming) phase-vocoder render, and the
varispeed written straight from its formulas (no table); the tests check the Rust kernels against
them, and the planned Tauri port can reuse the same checks.
"""
import numpy as np
from scipy import fft, signal

from deflutter.analysis import _parabolic
from deflutter.correction import _keep_curve


def track(freqs, db, center, search_pct=15.0, step_pct=0.5, min_conf_db=6.0, stick_db=0.5, relock_db=3.0,
          seed=None):
    n, nb = db.shape
    df, f_lo = freqs[1] - freqs[0], freqs[0]
    kc = int((center - f_lo) / df)  # search band: +-search_pct, but at least +-8 bins
    g0 = max(min(int((center * (1 - search_pct / 100) - f_lo) / df), kc - 8), 1)
    g1 = min(max(int(np.ceil((center * (1 + search_pct / 100) - f_lo) / df)), kc + 8), nb - 2)
    f_obs, conf = np.full(n, np.nan), np.zeros(n)
    if g1 - g0 < 4 or n == 0:
        return f_obs, conf
    band = db[:, g0:g1 + 1:max(1, (g1 - g0) // 64)]  # <= ~64 bins are plenty for a noise floor
    noise = np.median(band.astype(np.float32), axis=1)

    def peak(m, est, miss):
        half = max(est * step_pct / 100 * min(1 + miss, 4), 4 * df)
        a = max(int((est - half - f_lo) / df), g0)
        b = min(int(np.ceil((est + half - f_lo) / df)), g1)
        bins = np.arange(a, b + 1)
        k = a + int(np.argmax(db[m, a:b + 1] - stick_db * np.abs(bins - (est - f_lo) / df)))
        y0, y1, y2 = db[m, k - 1:k + 2].astype(np.float32)
        conf[m] = y1 - noise[m]
        if conf[m] >= min_conf_db + (relock_db if miss else 0) and a < k < b:
            f_obs[m] = f_lo + (k + float(_parabolic(y0, y1, y2))) * df

    half = max(center * step_pct / 100, 4 * df)
    a, b = max(int((center - half - f_lo) / df), g0), min(int((center + half - f_lo) / df), g1)
    if seed is None:
        seed = int(np.argmax(db[:, a:b + 1].max(axis=1).astype(np.float32) - noise))
    for frames in (range(seed, n), range(seed - 1, -1, -1)):
        est, miss = center, 0
        for m in frames:
            peak(m, est, miss)
            if np.isfinite(f_obs[m]):
                est, miss = f_obs[m], 0
            else:
                miss += 1
    return f_obs, conf


def _wrap(p):
    return p - 2 * np.pi * np.rint(p / (2 * np.pi))


def correct_region(x, r, keep, n_fft, hop, transient_db=6.0):
    x = np.asarray(x, np.float64)
    n_frames = 1 + (len(x) - n_fft) // hop
    nb = n_fft // 2 + 1
    k = np.arange(nb)
    omega = 2 * np.pi * k / n_fft
    win = signal.get_window("hann", n_fft)
    frames = np.lib.stride_tricks.sliding_window_view(x, n_fft, axis=0)[::hop]
    rise = 10 ** (transient_db / 20) if transient_db else np.inf
    y = np.zeros_like(x)
    wsum = np.zeros(len(x))
    phi_prev = mag_prev = psi = None
    block = 256
    for b0 in range(0, n_frames, block):
        X = fft.rfft(frames[b0:b0 + block] * win, axis=-1, workers=-1)
        Y = X.copy()
        M = X.sum(axis=1)
        PHI, MAG = np.angle(M), np.abs(M)
        OFFS = np.angle(X) - PHI[:, None] if X.shape[1] > 1 else None
        AMP = np.abs(X)
        for j in range(len(X)):
            m = b0 + j
            phi, mag = PHI[j], MAG[j]
            if psi is None or keep[m] == 0:
                psi, phi_prev, mag_prev = phi, phi, mag
                continue
            w_inst = omega + _wrap(phi - phi_prev - omega * hop) / hop
            q = k * r[m]
            qi = np.minimum(np.rint(q).astype(int), nb - 1)
            mag_out = np.interp(q, k, mag, right=0.0)
            w_out = np.interp(q, k, w_inst) / r[m]
            peaks = np.flatnonzero((mag_out[1:-1] > mag_out[:-2]) & (mag_out[1:-1] >= mag_out[2:])) + 1
            if len(peaks):
                psi_pk = psi[peaks] + hop * w_out[peaks]
                onset = mag[qi[peaks]] > rise * mag_prev[qi[peaks]]
                psi_pk = np.where(onset, phi[qi[peaks]], psi_pk)
                own = np.searchsorted((peaks[:-1] + peaks[1:]) / 2, k)
                psi_new = psi_pk[own] + phi[qi] - phi[qi[peaks]][own]
            else:
                psi_new = psi + hop * w_out
            psi_new = phi[qi] + keep[m] * _wrap(psi_new - phi[qi])
            mags = np.stack([np.interp(q, k, a, right=0.0) for a in AMP[j]])
            Y[j] = mags * np.exp(1j * (psi_new if OFFS is None else psi_new + OFFS[j][:, qi]))
            psi, phi_prev, mag_prev = _wrap(psi_new), phi, mag
        out = fft.irfft(Y, n=n_fft, axis=-1, workers=-1) * win
        for j in range(len(out)):
            s = (b0 + j) * hop
            y[s:s + n_fft] += out[j].T
            wsum[s:s + n_fft] += win ** 2
    return y / np.maximum(wsum, 1e-9)[:, None]


def render(x, sr, t_r, r, spans, n_fft=4096, overlap=8, tail_s=1.0, transient_db=6.0):
    """The original render, minus the process pool (regions are independent, so the output is the same)."""
    hop = n_fft // overlap
    pad = 2 * n_fft
    xp = np.pad(x, ((pad, pad), (0, 0)))
    regions = []
    for s, e in sorted(spans):
        a = max(int(s * sr), 0)
        b = min(int((e + tail_s) * sr) + 2 * pad, len(xp))
        if regions and a <= regions[-1][1]:
            regions[-1][1] = max(regions[-1][1], b)
        else:
            regions.append([a, b])
    y = xp.copy()
    for a, b in regions:
        tc = (a - pad + np.arange(1 + (b - a - n_fft) // hop) * hop + n_fft / 2) / sr
        rm = np.interp(tc, t_r, r, left=1.0, right=1.0)
        yr = correct_region(xp[a:b], rm, _keep_curve(tc, spans, tail_s), n_fft, hop, transient_db)
        y[a + n_fft:b - n_fft] = yr[n_fft:-n_fft]
    return y[pad:-pad].astype(x.dtype)


def varispeed(x, start, knots, ratio, n_out, zeros=32, beta=10.0):
    """x [samples, channels] resampled along a speed curve: output sample m is the input at the position
    where the integral of the ratio (linear between the knots, which count from input sample `start`)
    reaches m. Kaiser-windowed sinc, widened by 1/ratio where the ratio is under 1, unit gain."""
    tau = np.concatenate(([0.0], np.cumsum(np.diff(knots) * (ratio[1:] + ratio[:-1]) / 2)))
    m = np.arange(n_out, dtype=float)
    i = np.clip(np.searchsorted(tau, m, side="right") - 1, 0, len(knots) - 2)
    c = np.maximum(m - tau[i], 0)
    slope = (ratio[i + 1] - ratio[i]) / (knots[i + 1] - knots[i])
    r = np.sqrt(np.maximum(ratio[i] ** 2 + 2 * slope * c, 0))
    p = knots[i] + 2 * c / (ratio[i] + r)
    whole = np.floor(p)
    frac, base, fc = p - whole, start + whole.astype(np.int64), np.minimum(r, 1.0)
    half = int(np.ceil(zeros / fc.min()))
    y, wsum = np.zeros((n_out, x.shape[1])), np.zeros(n_out)
    for j in range(1 - half, half + 1):
        u = (j - frac) * fc
        w = np.where(np.abs(u) < zeros,
                     np.sinc(u) * np.i0(beta * np.sqrt(np.clip(1 - (u / zeros) ** 2, 0, 1))) / np.i0(beta), 0.0)
        wsum += w
        k = base + j
        ok = (k >= 0) & (k < len(x))
        y[ok] += w[ok, None] * x[k[ok]]
    return (y / wsum[:, None]).astype(np.float32)
