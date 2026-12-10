"""Numerical tests on deterministic synthetic signals (doc §7): tracking, stability, detection, profile,
correction, duration, determinism, the non-global case, export and persistence; plus one offscreen run
of the window (one-button correction, the pencil and the actions on a selection, guides and grid)."""
import os
from functools import lru_cache

import numpy as np
import pytest
import soundfile as sf

from deflutter import analysis as A
from deflutter import _native, audio, correction
from deflutter.store import Store, cache_key

SR, N_FFT, HOP = 48000, 8192, 512
SMOOTH = N_FFT / (2 * np.pi * SR)  # the UI's "auto" smoothing: what the analysis window cannot resolve
FREQS = (440, 880, 1500, 3000)


@lru_cache(maxsize=None)
def pipeline(name, deviating=None, channels=1):
    """Analyse + detect + correct a synthetic signal, the way the GUI does (all references enabled)."""
    prof = audio.PROFILES[name]
    x = audio.synth(prof, deviating=deviating and set(deviating), channels=channels)
    t, f, db = A.stft_db(x.mean(1), SR, N_FFT, HOP, fmin=20)
    refs = {round(r["f0"]): r for r in A.propose_references(f, db)}
    moving = [r for r in refs.values() if r["kind"] == "moving"]
    es = [r["f_obs"] / r["f0"] - 1 for r in moving]
    e = A.combine(es)
    on, off = A.thresholds(e)
    events = A.detect_events(t, e, on, off, roll=0.15)
    profiles = [A.fit_profile(t, e, s, en, 0.15, SMOOTH) for s, en in events]
    y, regions = correction.render(x, SR, t, A.ratio_curve(t, profiles), events)
    _, _, db2 = A.stft_db(y.mean(1), SR, N_FFT, HOP, fmin=20)
    e2 = A.combine([A.track(f, db2, r["center"])[0] / r["f0"] - 1 for r in moving])
    return dict(x=x, y=y, t=t, f=f, db=db, refs=refs, moving=moving, es=es, e=e, thr=(on, off), events=events,
                profiles=profiles, e2=e2, regions=regions, true_e=prof(t) - 1)


def test_tracking_accuracy_on_stable_tones():
    x = audio.synth(None)
    t, f, db = A.stft_db(x[:, 0], SR, N_FFT, HOP, fmin=20)
    for f_true in FREQS:
        f_obs, _ = A.track(f, db, f_true * 1.004)  # start slightly off: the tracker must find the tone
        err = np.abs(f_obs - f_true)
        assert np.isfinite(f_obs).mean() > 0.99
        assert np.nanmean(err) < 0.2 and np.nanmax(err) < 1.0, f_true


def test_f0_is_robust_to_the_anomaly():
    p = pipeline("gaussian")
    for f_true in FREQS:
        assert abs(p["refs"][f_true]["f0"] - f_true) < 0.5


def test_references_are_classified():
    p = pipeline("gaussian")
    assert {round(r["f0"]) for r in p["moving"]} == set(FREQS)
    assert p["refs"][60]["kind"] == "fixed"  # the additive machine hum does not follow the deviation


@pytest.mark.parametrize("name, n_events", [("step", 1), ("gaussian", 1), ("ramp", 1), ("multi", 3)])
def test_detection_profile_and_correction(name, n_events):
    p = pipeline(name)
    t, e, true_e = p["t"], p["e"], p["true_e"]
    assert len(p["events"]) == n_events
    # every frame where the true deviation is clearly above the release threshold is inside an event
    inside = np.zeros(len(t), bool)
    for s, en in p["events"]:
        inside |= (t >= s) & (t <= en)
    assert inside[np.abs(true_e) > 2 * p["thr"][1]].all()
    # edges: event bounds (minus the 150 ms roll) within a few hops of where |true e| crosses release
    for s, en in p["events"]:
        m = (t >= s) & (t <= en) & (np.abs(true_e) > p["thr"][1])
        assert abs(t[m][0] - (s + 0.15)) < 4 * HOP / SR + 0.05
        assert abs(t[m][-1] - (en - 0.15)) < 4 * HOP / SR + 0.05
    # profile: RMS error below 10 % of the peak deviation
    for tt, ee in p["profiles"]:
        ref = np.interp(tt, t, true_e)
        assert np.sqrt(np.mean((ee - ref) ** 2)) < 0.1 * np.abs(ref).max()
    # correction: residual deviation on the references reduced by at least 10 dB (doc §7.3)
    before, after, red = A.residual(t, e, p["e2"], p["events"])
    assert red > 10, (before, after)
    # the speed is steady between the anomalies: this is where Correct leaves the rest untouched
    assert A.leftover(t, e, p["events"]) < A.CENT


def test_duration_and_integrity_stereo():
    p = pipeline("step", channels=2)
    x, y = p["x"], p["y"]
    assert y.shape == x.shape and y.dtype == x.dtype
    assert np.isfinite(y).all()
    # outside the rewritten regions the signal is bit-identical; inside, both channels were corrected
    untouched = np.ones(len(x), bool)
    for a, b in p["regions"]:
        untouched[a:b] = False
    assert np.array_equal(x[untouched], y[untouched])
    assert np.abs(y[~untouched] - x[~untouched]).max(axis=0).min() > 1e-3
    # stereo image: channel 1 is 0.7 * channel 0 (+ independent noise) and must stay so
    a, b = p["regions"][0]
    ratio = np.sqrt(np.mean(y[a:b, 1] ** 2) / np.mean(y[a:b, 0] ** 2))
    assert abs(ratio - 0.7) < 0.01


def test_regions_merge_and_render_is_deterministic():
    x = audio.synth(audio.PROFILES["multi"], dur=20.0)
    t = np.linspace(0, 20, 2000)
    r = audio.PROFILES["multi"](t)
    spans = [(2.5, 6.5), (8, 12), (13.5, 17.5)]
    y1, regions = correction.render(x, SR, t, r, spans, tail_s=0.5)
    y2, _ = correction.render(x, SR, t, r, spans, tail_s=0.5)
    assert len(regions) == 3 and np.array_equal(y1, y2)


def test_non_global_deviation_is_flagged():
    """Only the 1500 Hz component deviates: not a global speed change (doc §6, §7.1)."""
    p = pipeline("gaussian", deviating=(2,))
    assert [round(r["f0"]) for r in p["moving"]] == [1500]
    s, en = p["events"][0]
    status, _ = A.coherence(p["t"], p["es"], ["1500"], p["e"], s, en, p["thr"][1])
    assert status == "unverified"  # one moving reference only ...
    every = [r["f_obs"] / r["f0"] - 1 for r in p["refs"].values()]
    status, msg = A.coherence(p["t"], every, list(map(str, p["refs"])), p["e"], s, en, p["thr"][1])
    assert status == "incoherent"  # ... and the other components contradict it
    assert "1500" in msg and "440" in msg


def test_continuous_wow_is_flattened():
    """No stable stretch: detection sees (almost) nothing, one profile over the whole file fixes it."""
    x = audio.synth(audio.PROFILES["wow"], channels=2)
    t, f, db = A.stft_db(x, SR, N_FFT, HOP, fmin=20)  # multichannel input, mixed per block
    moving = [r for r in A.propose_references(f, db) if r["kind"] == "moving"]
    # no stable stretch: f0 is the median speed, a little off the true nominal
    assert len(moving) == len(FREQS) and all(abs(r["f0"] / fr - 1) < 3e-3 for r, fr in zip(moving, FREQS))
    e = A.combine([r["f_obs"] / r["f0"] - 1 for r in moving])
    events = A.detect_events(t, e, *A.thresholds(e))
    assert len(events) <= 1 and A.leftover(t, e, events) > A.CENT  # ... so Correct takes the whole range
    profile = A.fit_profile(t, e, 0.0, 20.0, 0.15, SMOOTH, (True, True), (0.0, 20.0))
    y, regions = correction.render(x, SR, t, A.ratio_curve(t, [profile]), [(0.0, 20.0)])
    assert regions == [(0, len(x))]
    _, _, db2 = A.stft_db(y, SR, N_FFT, HOP, fmin=20)
    e2 = A.combine([A.track(f, db2, r["center"])[0] / r["f0"] - 1 for r in moving])
    before, after, red = A.residual(t, e, e2, [(1.0, 19.0)])
    assert red > 20, (before, after)


def test_hand_layer_and_quantized_pencil():
    """What is drawn by hand: pieces of straight segments that replace one another in time, a curve
    reduced to few points, and a shaky freehand stroke quantized into steady ones."""
    p = pipeline("multi")
    t, e = p["t"], p["e"]
    points = A.hand_points(t, e, A.CENT / 2)
    drawn = A.hand_curve([dict(pts=points)], t)
    assert len(points) < len(t) / 10 and np.abs(drawn - e).max() < 1.05 * A.CENT / 2
    # a piece covers only the time between its first and last point; one point is no line at all
    one = A.hand_draw([], [[6, 0.002], [5, 0.001]])
    assert np.isnan(A.hand_curve(one, t)[(t < 5) | (t > 6)]).all() and A.hand_draw(one, [[5.5, 0.0]]) is one
    # a new stroke replaces what it covers and cuts the rest there, keeping its shape up to the cut
    two = A.hand_draw(one, [[5.5, 0.0], [7.0, 0.0]], f0=440.0)
    assert [[q[0] for q in piece["pts"]] for piece in two] == [[5.0, 5.5], [5.5, 7.0]]
    assert abs(two[0]["pts"][1][1] - 0.0015) < 1e-12 and two[1]["f0"] == 440.0
    assert A.hand_cut(two, 5.25, 6.0)[1]["pts"][0] == [6.0, 0.0] and A.hand_cut(two, 0, 10) == []
    # the pencil: 4 s drawn at 20 with a tremor of 3 -> points one step apart, the tremor averaged out
    step = A.pencil_step(0.013)  # 13 ms in a pixel: the round number under 10 pixels
    q = A.quantize([[10 + k * 0.01, 20 + 3 * np.sin(k * 1.7)] for k in range(400)], step)
    assert step == 0.1 and np.allclose(np.diff(q[:, 0]), 0.1) and np.abs(q[1:-1, 1] - 20).max() < 0.5
    assert A.pencil_step(0.013, grid=0.25) == 0.25 and A.pencil_step(1e-5, floor=0.01) == 0.01
    assert [A.auto_params(sr)["n_fft"] for sr in (44100, 48000, 96000, 192000)] == [4096, 4096, 8192, 16384]


def test_window_corrects_in_one_click_and_by_hand(tmp_path):
    """The window, offscreen: Correct from nothing, timing, then by hand (the actions on a selection and
    the pencil on both plots), guides and grid, and a file corrected by hand alone."""
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    # skipped where Qt cannot load (no libEGL): an ImportError, which importorskip no longer takes by itself
    QtWidgets = pytest.importorskip("PySide6.QtWidgets", exc_type=ImportError)
    from PySide6.QtCore import QPointF

    from deflutter.ui import MainWindow, _Stream

    app = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
    # playback: the audio sink asks how much is left before it reads, and stops at once on a 0
    stream = _Stream(lambda a, b: np.zeros((b - a, 2), np.float32), 1000, 0, 1000, SR, SR, 2)
    assert stream.bytesAvailable() == 4000 and len(stream.read(4000)) == 4000 and stream.bytesAvailable() == 0
    sf.write(tmp_path / "wow.wav", audio.synth(audio.PROFILES["wow"]), SR, subtype="PCM_24")
    win = MainWindow(data_dir=tmp_path / "data")
    win._warn = pytest.fail
    win.new_project(tmp_path / "wow.wav")
    win.wait_idle()
    assert win.params["n_fft"] == 4096  # chosen from the sample rate

    win.correct()  # analysis -> what to correct -> render, each started by the one before
    win.wait_idle()
    t = win.ana[0]
    assert [ev["user"] for ev in win.state["events"]] == [True]  # continuous wow: the whole range
    assert win.y.shape == win.x.shape and A.residual(t, win.e_comb, win.e_after, [(1.0, 19.0)])[2] > 20

    win._set_param("timing", True)  # every stretch replayed at the right speed: timing too, a new length
    assert win.state["events"][0]["timing"] and "Edited" in win.residual_label.text()
    win.correct()
    win.wait_idle()
    assert len(win.y) != len(win.x) and "Timing corrected" in win.residual_label.text()
    assert A.residual(t, win.e_comb, win.e_after, [(1.0, 19.0)])[2] > 20  # measured on the time of the source
    assert abs(np.interp(win.duration, *win.tmap) - len(win.y) / SR) < 1e-9
    win.export_to(tmp_path / "timed.wav")
    win.wait_idle()
    assert sf.info(str(tmp_path / "timed.wav")).frames == len(win.y)
    win._clear_render()
    win.render()  # from the cache: the same audio, nothing recomputed
    win.wait_idle()
    assert sf.info(str(tmp_path / "timed.wav")).frames == len(win.y) and win.tmap is not None
    win._set_param("timing", False)

    # select + action: a straight line across the selection, then the selection out of what is corrected
    at = lambda sec: win.e_comb[np.searchsorted(t, sec)]  # noqa: E731
    win._selection_changed((8.0, 9.0))
    win._act("interp")
    ends = np.interp([8.0, 9.0], t, win.e_meas)
    assert len(win.state["hand"]) == 1 and "Edited" in win.residual_label.text()
    assert abs(at(8.5) - np.interp(t[np.searchsorted(t, 8.5)], [8.0, 9.0], ends)) < 1e-9
    win._act("smooth")
    assert len(win.state["hand"]) == 1 and len(win.state["hand"][0]["pts"]) > 2
    win._act("none")
    assert [(ev["start"], ev["end"]) for ev in win.state["events"]] == [(0.0, 8.0), (9.0, 20.0)]
    assert not win.state["hand"]
    for _ in range(3):
        win.undo()
    assert not win.state["hand"] and len(win.state["events"]) == 1
    n = len(win.undo_stack)
    win._act("reset")  # nothing drawn there: nothing changes, nothing to undo
    assert len(win.undo_stack) == n

    # the pencil on the deviation plot, through the plot: a shaky stroke, one point per step of the grid
    win.resize(1400, 900)
    win.show()
    app.processEvents()
    win._set_tool("P")
    win._set_param("grid_t", 0.5)
    assert win.plot.tool == "P" and win.plot.pencil_step() == 0.5
    for k in range(101):
        win.plot._inked(1, QPointF(5 + k * 0.01, 10 + np.sin(k)), k == 100, False)
    piece = win.state["hand"][0]
    assert [a for a, _ in piece["pts"]] == [5.0, 5.5, 6.0] and abs(A.cents(at(5.5)) - 10) < 0.5
    win._stroke("dev", [[7.0, 0.0]], True)  # Shift+click: a straight line from the last point
    assert len(win.state["hand"]) == 2 and abs(at(6.5) - piece["pts"][-1][1] / 2) < 1e-4
    assert len(win.state["events"]) == 1  # drawn inside the stretch: nothing to add

    # on the spectrogram: over a reference it is read against that nominal frequency...
    f0 = min(win.state["tracks"], key=lambda tr: abs(tr["f0"] - 3000))["f0"]
    win._stroke("spec", [[10.0, 3003.0], [11.0, 3003.0]], False)
    assert abs(at(10.5) - (3003 / f0 - 1)) < 1e-9 and win.state["hand"][-1]["f0"] == f0
    # ... and far from any line it is a tone of its own, whose nominal frequency can then be moved
    n = len(win.state["tracks"])
    win._stroke("spec", [[12.0, 6000.0], [12.5, 6030.0], [13.0, 6000.0]], False)
    drawn = win.state["tracks"][-1]
    assert len(win.state["tracks"]) == n + 1 and drawn["drawn"] and drawn["kind"] == "by hand" and drawn["f0"] == 6000.0
    win._set_f0(drawn, 6010.0)
    piece = win.state["hand"][-1]
    assert piece["f0"] == 6010.0 and abs(6010 * (1 + piece["pts"][1][1]) - 6030) < 1e-9  # the line stays on the tone
    win.correct()  # what was drawn is not measured, the rest still is
    win.wait_idle()
    assert win.e_after is not None and np.isfinite(win.y).all() and "drawn by hand" in win.residual_label.text()

    # guides and grid: both snap
    win._set_tool("T")
    win.plot._add_guide("t", 5.0)
    win.plot._add_guide("c", 12.0)
    win.plot._guides_edited()
    assert win.state["guides"] == dict(f=[], t=[5.0], c=[12.0]) and win.plot._snap("t", 5.0 + 1e-6) == 5.0
    win._set_param("grid_snap", True)
    assert win.plot._snap("t", 7.5 + 1e-6) == 7.5 and win.plot._snap("c", 12.01) == 12.0
    win._set_param("snap", False)
    assert win.plot._snap("t", 7.5 + 1e-6) != 7.5
    win._set_param("dev_pane", False)
    assert not win.plot.dev.isVisible()
    win._set_param("dev_pane", True)

    # by hand and nothing else: no tones are searched for, Correct renders the drawing alone
    prof = audio.PROFILES["gaussian"]
    sf.write(tmp_path / "dip.wav", audio.synth(prof), SR, subtype="PCM_24")
    win.new_project(tmp_path / "dip.wav")
    win.wait_idle()
    trace = np.arange(4.0, 16.01, 0.25)
    win._stroke("spec", np.c_[trace, 3000 * prof(trace)].tolist(), False)
    win._guide_as_f0(3000.0)  # where the tone should be: the trace stays on the tone
    win.correct()
    win.wait_idle()
    assert win.ana is None and win.state["analysis"] is None and [tr["kind"] for tr in win.state["tracks"]] == ["by hand"]
    assert [ev["status"] for ev in win.state["events"]] == ["by hand"] and "No tracked tone" in win.residual_label.text()
    t, f, db = A.stft_db(win.x[:, 0], SR, N_FFT, HOP, fmin=20)
    before = A.track(f, db, 3000)[0] / 3000 - 1
    after = A.track(f, A.stft_db(win.y[:, 0], SR, N_FFT, HOP, fmin=20)[2], 3000)[0] / 3000 - 1
    assert A.residual(t, before, after, [(5.0, 15.0)])[2] > 20
    win.close()
    app.processEvents()


def test_coherence_compares_curves_not_means():
    t = np.arange(0, 10, 0.01)
    a = 0.01 * np.sin(2 * np.pi * 0.5 * t)
    b = 0.01 * np.sin(2 * np.pi * 0.5 * t + 2)  # same size and (zero) mean, different curve
    assert A.coherence(t, [a, a + 1e-5], ["a", "a2"], a, 0, 10, 1e-3)[0] == "coherent"
    assert A.coherence(t, [a, b], ["a", "b"], (a + b) / 2, 0, 10, 1e-3)[0] == "incoherent"


def test_rust_kernels_match_the_numpy_reference():
    """deflutter-core vs the NumPy originals in tests/reference.py (the oracle for future ports)."""
    import reference

    x = audio.synth(audio.PROFILES["multi"], channels=2)
    t, f, db = A.stft_db(x, SR, N_FFT, HOP, fmin=20)
    for c in A.find_candidates(f, db):
        (f1, c1), (f2, c2) = A.track(f, db, c), reference.track(f, db, c)
        assert np.array_equal(np.isnan(f1), np.isnan(f2))
        assert np.nanmax(np.abs(f1 - f2)) < 1e-6 and np.abs(c1 - c2).max() < 1e-6
    t = np.linspace(0, 20, 2000)
    r, spans = audio.PROFILES["multi"](t), [(0.0, 6.5), (8, 12), (13.5, 20.0)]  # incl. both file edges
    y, _ = correction.render(x, SR, t, r, spans, tail_s=0.5)
    assert np.abs(y - reference.render(x, SR, t, r, spans, tail_s=0.5)).max() < 1e-6
    # varispeed: slowed and sped up (the widened, anti-aliasing kernel), and running past both ends of x
    knots = np.array([0.0, 3000.0, 9000.0, 20000.0])
    ratio = np.array([1.0, 1.25, 0.7, 1.0])
    y = np.zeros((19000, 2), np.float32)
    _native.varispeed(x[:20000], -300, knots, ratio, y)
    assert np.abs(y - reference.varispeed(x[:20000], -300, knots, ratio, len(y))).max() < 1e-6


def test_varispeed_corrects_pitch_and_timing():
    """A tone recorded on a wobbling tape comes back as the steady tone, sample for sample: the phase
    of a 1 kHz tone is a clock, so this checks the timing as well as the pitch."""
    t = np.arange(4 * SR) / SR
    r = 1 + 0.03 * np.exp(-0.5 * ((t - 1.5) / 0.3) ** 2) - 0.02 * np.exp(-0.5 * ((t - 2.6) / 0.2) ** 2)
    x = np.sin(2 * np.pi * 1000 * np.cumsum(r) / SR)[:, None].astype(np.float32)
    tt = np.arange(0.5, 3.5001, 0.005)  # the stretch to correct, on a 5 ms grid; r is 1 at both its ends
    ee = np.interp(tt, t, r) - 1
    y, (t_in, t_out), pieces = correction.varispeed(x, SR, [(tt, ee)])
    a, b = int(0.5 * SR), int(3.5 * SR)
    grown = len(y) - len(x)
    assert grown == round(np.sum(r[a:b] - 1)) and len(pieces[0]) == b - a + grown  # longer by the integral of e
    assert np.array_equal(y[:a], x[:a]) and np.array_equal(y[b + grown:], x[b:])  # around it: copied, shifted
    steady = np.sin(2 * np.pi * 1000 * (np.cumsum(r)[a] + np.arange(b - a + grown)) / SR)
    assert np.abs(pieces[0][:, 0] - steady).max() < 0.08  # within the half sample given up for a whole length
    k = tt * SR - a  # the kernel alone, on the measured curve as it is: 0.005 rad at 1 kHz is under a microsecond
    exact = np.zeros((b - a + grown - 1, 1), np.float32)
    _native.varispeed(x, a, k, 1 + ee, exact)
    assert np.abs(exact[:, 0] - steady[:len(exact)]).max() < 0.005
    assert abs(np.interp(3.5, t_in, t_out) - (3.5 + grown / SR)) < 1e-9 and np.interp(0.25, t_in, t_out) == 0.25
    again = correction.varispeed(x, SR, [(tt, ee)], cached=[p.copy() for p in pieces])[0]
    assert np.array_equal(again, y)


def test_export_roundtrip(tmp_path):
    x = audio.synth(None, dur=1.0, channels=2) * 6  # deliberately clipping
    clipped = audio.export(tmp_path / "out.wav", x, SR, "24")
    y, sr = audio.load(tmp_path / "out.wav")
    assert clipped > 0 and sr == SR and y.shape == x.shape and np.abs(y).max() <= 1.0
    assert audio.export(tmp_path / "out.flac", x / 8, SR, "16") == 0
    assert sf.info(str(tmp_path / "out.flac")).frames == len(x)


def test_store_roundtrip(tmp_path):
    st = Store(tmp_path)
    state = dict(params=dict(k_on=4.0), selection=[1.0, 2.0], tracks=[dict(f0=440.0)], events=[])
    pid = st.create_project("demo", tmp_path / "a.wav", "abc", SR, 2, 1000, state)
    state["selection"] = None
    st.save_state(pid, state)
    st = Store(tmp_path)  # reopen: schema migration must be a no-op
    row = st.project(pid)
    assert row["name"] == "demo" and '"selection": null' in row["state_json"]
    key = cache_key("abc", np.arange(3), dict(a=1))
    assert key == cache_key("abc", np.arange(3), dict(a=1)) != cache_key("abc", np.arange(4), dict(a=1))
    st.save_arrays(key, a=np.arange(5))
    assert np.array_equal(st.load_arrays(key)["a"], np.arange(5))
    c1 = st.add_correction(pid, key, {}, st.cache_path(key))
    c2 = st.add_correction(pid, key, {}, st.cache_path(key))
    assert st.active_correction(pid)["id"] == c2 != c1
    st.add_export(pid, c2, tmp_path / "o.wav", "wav", SR, "24")
    st.delete_project(pid)
    assert st.project(pid) is None and not st.db.execute("SELECT * FROM exports").fetchall()
