"""The two ways to apply a speed correction: pitch only (phase vocoder, same length) and pitch with
timing (varispeed, at the end of this file).

Constant-duration, time-varying pitch correction with a phase vocoder (doc §3.4).

Every STFT frame m is pitch-shifted in the frequency domain by 1/r_m: output bin k takes the magnitude
found at source bin q = k * r_m and a phase advanced by the corrected instantaneous frequency, so
f_out = f_in / r(t) while the frames stay on the original time grid (same sample count, events stay put).

- Identity phase locking (Laroche & Dolson): only spectral peaks are phase-propagated; the bins around
  each peak keep their original phase relation to it, which avoids most of the "phasiness".
- Transient preservation: a peak whose magnitude jumps up resets to the input phase.
- Resync: after an event, the accumulated phase offset is faded out over `tail_s` seconds so the output
  returns exactly to the original signal (frequency error during the fade <= 1 / (2 * tail_s) Hz).
- Stereo: one phase trajectory computed on the channel sum; every channel keeps its own phase offset
  relative to it, so the stereo image is preserved and all channels get the same correction.

The whole region render runs in Rust (deflutter-core, GIL released) as a pipeline over blocks of
frames: the phase recursion is sequential, the FFTs and everything else run on the other cores at the
same time. A region streams straight into the output, so memory does not grow with its length. No Qt.
"""
import numpy as np
from scipy import signal

from . import _native


def correct_region(x, a, b, r, keep, n_fft, hop, out, transient_db=6.0, progress=None):
    """Phase-vocoder pitch correction of the frames of x [samples, channels] (float32) between a and b.

    Frame m covers x[a + m*hop : a + m*hop + n_fft], with zeros outside x (a may be negative, b past the
    end). r[m] is its frequency ratio; keep[m] the fraction of the phase-vocoder phase offset kept at
    that frame (0 = pass the input frame through untouched). The samples with full overlap-add support,
    [a + n_fft, b - n_fft) within x, are written to out (float32, indexed like x); nothing else is touched.
    """
    lo, hi = max(a + n_fft, 0), min(b - n_fft, len(x))
    if lo < hi:
        rise = 10 ** (transient_db / 20) if transient_db else np.inf
        _native.correct_region(x, a, np.ascontiguousarray(r, float), np.ascontiguousarray(keep, float),
                               signal.get_window("hann", n_fft), hop, rise, out[lo:hi], lo, progress)


def _keep_curve(tc, spans, tail_s):
    """Per-frame fraction of the phase offset to keep: 1 inside events, a ramp to 0 after each.

    The ramp g(t) is turned into per-frame factors g[m] / g[m-1] so that the *product* over the tail
    (what the recursion applies to the offset) is the linear fade itself.
    """
    g = np.zeros_like(tc)
    for s, e in spans:
        g = np.maximum(g, ((tc >= s) & (tc <= e)).astype(float))
        g = np.maximum(g, np.where(tc > e, 1 - (tc - e) / tail_s, 0).clip(0, 1))
    prev = np.concatenate(([0.0], g[:-1]))
    return np.where(prev > 0, g / np.where(prev > 0, prev, 1), g)


def render(x, sr, t_r, r, spans, n_fft=4096, overlap=8, tail_s=1.0, transient_db=6.0, progress=None):
    """Corrected copy of x [samples, channels] (float32); samples outside the processed regions are untouched.

    r(t) is given on the time grid t_r (1 outside the events); spans are the (start, end) seconds of the
    enabled events. Regions are rendered one after the other, each on all cores.
    Returns (y, regions) with regions = [(a, b)] sample ranges that were rewritten.
    """
    hop = n_fft // overlap
    pad = 2 * n_fft  # regions start/end this far outside their events, so their edges are fully supported
    regions = []
    for s, e in sorted(spans):
        a = max(int(s * sr), 0) - pad
        b = min(int((e + tail_s) * sr) + pad, len(x) + pad)
        if regions and a <= regions[-1][1]:
            regions[-1][1] = max(regions[-1][1], b)
        else:
            regions.append([a, b])
    y = x.copy()
    for i, (a, b) in enumerate(regions):
        tc = (a + np.arange(1 + (b - a - n_fft) // hop) * hop + n_fft / 2) / sr
        rm = np.interp(tc, t_r, r, left=1.0, right=1.0)
        report = progress and (lambda f, i=i: progress((i + f) / len(regions)))  # may raise to cancel
        correct_region(x, a, b, rm, _keep_curve(tc, spans, tail_s), n_fft, hop, y, transient_db, report)
    assert y.shape == x.shape  # duration preserved by construction (doc requirement 8)
    return y, [(max(a, 0), min(b, len(x))) for a, b in regions]


def varispeed(x, sr, profiles, progress=None, cached=None):
    """Timing corrected with the pitch: every profile (times, deviation) is a stretch of x [samples,
    channels] (float32) replayed at the right speed, i.e. resampled along r = 1 + deviation.

    A tape running at r times its speed squeezes r seconds of programme into one second, so a stretch
    comes out longer by the integral of its deviation. The samples around the stretches are copied
    bit for bit, only shifted: each stretch is given a whole number of samples, by a correction to r of
    less than one part in a million.

    Returns (y, (t_in, t_out), pieces): the knots of the time map in seconds (straight lines between
    them: np.interp converts either way), and the resampled stretches, which are views of y and all a
    cache needs to keep. `cached` holds such pieces from an earlier call: then nothing is computed.
    """
    n, plans = len(x), []
    for tt, ee in sorted(((np.asarray(tt, float), np.asarray(ee, float)) for tt, ee in profiles), key=lambda p: p[0][0]):
        if plans and tt[0] <= plans[-1][0][-1]:  # overlapping stretches add up, as in ratio_curve
            t0, e0 = plans.pop()
            tu = np.union1d(t0, tt)
            tt, ee = tu, np.interp(tu, t0, e0, left=0, right=0) + np.interp(tu, tt, ee, left=0, right=0)
        plans.append((tt, ee))
    regions = []  # (first input sample, end, knots in samples from the first, ratio there, output samples)
    for tt, ee in plans:
        a, b = (int(np.clip(round(v * sr), 0, n)) for v in (tt[0], tt[-1]))
        k = np.clip(tt * sr - a, 0, b - a)
        k[0], k[-1] = 0, b - a
        keep = np.concatenate(([True], np.diff(k) > 0))  # the kernel wants increasing knots
        k, r = k[keep], np.maximum(1 + ee[keep], 0.1)
        if len(k) < 2:
            continue
        area = lambda v: float(np.sum(np.diff(k) * (v[1:] + v[:-1]) / 2))  # noqa: E731
        w = np.sin(np.pi * k / k[-1]) ** 2  # the rounding is spread over the stretch, none of it at the edges
        n_out = int(round(area(r)))
        if area(w) > 0:
            r = r + (n_out - area(r)) * w / area(w)
        regions.append((a, b, k, r, n_out))

    y = np.empty((n + sum(n_out - (b - a) for a, b, _, _, n_out in regions), x.shape[1]), np.float32)
    t_in, t_out, pieces, i, o = [0.0], [0.0], [], 0, 0  # i, o: input and output samples done
    for j, (a, b, k, r, n_out) in enumerate(regions):
        y[o:o + a - i] = x[i:a]
        o += a - i
        piece = y[o:o + n_out]
        if cached is None:
            report = progress and (lambda f, j=j: progress((j + f) / len(regions)))  # may raise to cancel
            _native.varispeed(x, a, k, r, piece, report)
        else:
            piece[:] = cached[j]
        tau = np.concatenate(([0.0], np.cumsum(np.diff(k) * (r[1:] + r[:-1]) / 2)))
        t_in += ((a + k) / sr).tolist()
        t_out += ((o + tau) / sr).tolist()
        pieces.append(piece)
        i, o = b, o + n_out
    y[o:] = x[i:]
    return y, (np.array(t_in + [n / sr]), np.array(t_out + [len(y) / sr])), pieces
