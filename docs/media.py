"""The pictures of the documentation: screenshots and short animations of the real window, driven
offscreen with real mouse events on synthetic recordings, and the figures of the theory chapters.

    uv run --group docs python docs/media.py [act ...]    # every act, or only those named

Acts: first, steps, hand, manual (the window), figures (the theory). The pictures go to docs/img and docs/fig
and are committed, so building the documentation needs Sphinx alone. Run it again when the window
changes. The act "tapes" only writes the demo recordings of the tutorial to demo/.
"""
import os
import shutil
import sys
import tempfile
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import numpy as np  # noqa: E402
import pyqtgraph as pg  # noqa: E402
import soundfile as sf  # noqa: E402
from PIL import Image  # noqa: E402
from PySide6 import QtCore, QtGui, QtWidgets  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from deflutter import analysis as A  # noqa: E402
from deflutter.audio import bump  # noqa: E402
from deflutter.ui import MainWindow  # noqa: E402

Qt = QtCore.Qt
OUT = Path(__file__).resolve().parent / "img"
WORK = Path(__file__).resolve().parent.parent / "build" / "docs-media"
SR = 48000
SIZE = (1500, 900)  # the toolbar needs about 1480 pixels to show every button
NOMOD = Qt.KeyboardModifier.NoModifier
LEFT = Qt.MouseButton.LeftButton
PILOT, PILOT2, FIXED = 15625.0, 19000.0, 17500.0

# r(t), the speed of the tape, for each demo recording
SPEEDS = {
    # a tape that wobbles all the time, with two accidents on top
    "tape": lambda t: (1 + 0.0025 * np.sin(2 * np.pi * 0.31 * t) + 0.0012 * np.sin(2 * np.pi * 0.9 * t + 1)
                       + 0.014 * bump(t, 9, 12, 0.5) - 0.02 * np.exp(-0.5 * ((t - 24) / 0.8) ** 2)),
    # a steady tape with three accidents
    "steady": lambda t: (1 + 0.014 * bump(t, 9, 12, 0.5) - 0.02 * np.exp(-0.5 * ((t - 24) / 0.8) ** 2)
                         + 0.009 * bump(t, 31, 34.5, 0.6)),
}


def tape(kind, dur=40.0, alone=False, glitch=None):
    """A synthetic tape transfer, stereo: a tune, two tones recorded with it (15 625 Hz, the line whistle
    of a television set, and 19 kHz, the pilot of FM stereo), one added by the transfer (17.5 kHz), hiss.
    alone: only the 15 625 Hz tone follows the speed (not a speed error). glitch: seconds at which an
    interference next to the two tones pulls the tracking away for a moment."""
    t = np.arange(int(SR * dur)) / SR
    tau = np.cumsum(SPEEDS[kind](t)) / SR  # programme time: what the tape recorded when
    prog = t if alone else tau
    rng = np.random.default_rng(1)
    x = np.zeros(len(t))
    for start in np.arange(0, dur, 0.25):  # notes of any pitch: no partial stays long enough to pass for a pilot
        i0, i1 = np.searchsorted(prog, [start, start + 1.8])
        s, f, vib = prog[i0:i1] - start, 110 * 2 ** rng.uniform(0, 3.5), rng.uniform(4.5, 6.5)
        s = s + 0.006 / (2 * np.pi * vib) * np.sin(2 * np.pi * vib * s)  # vibrato, as played instruments have
        for h in range(1, 8):
            x[i0:i1] += 0.22 / h ** 1.4 * np.sin(2 * np.pi * f * h * s) * np.exp(-s / 0.4) * np.minimum(s / 0.01, 1)
    x += 0.02 * np.sin(2 * np.pi * PILOT * tau) + 0.012 * np.sin(2 * np.pi * PILOT2 * prog)
    x += 0.008 * np.sin(2 * np.pi * FIXED * t)
    if glitch:
        g = bump(t, glitch, glitch + 0.25, 0.05)
        x += g * (0.09 * np.sin(2 * np.pi * PILOT * 1.004 * t) + 0.055 * np.sin(2 * np.pi * PILOT2 * 1.004 * t))
    out = np.stack([x, 0.8 * x], axis=1) + 10 ** (-66 / 20) * rng.standard_normal((len(t), 2))
    return (0.7 * out).astype(np.float32)


# ---------------------------------------------------------------------------------------------------
# the stage: one window, a painted mouse pointer, frames for the animations
# ---------------------------------------------------------------------------------------------------
app = win = plot = vp = None
ptr, pressed, frames = QtCore.QPoint(750, 450), False, []
ARROW = [(0, 0), (0, 17), (4, 13), (7, 20), (10, 19), (7, 12), (12, 12)]


def pump(n=6):
    for _ in range(n):
        app.processEvents()


def open_tape(name, **how):
    """A fresh window on a demo recording (written on first use)."""
    global win, plot, vp
    if win is not None:
        win.close()
    WORK.mkdir(parents=True, exist_ok=True)
    path = WORK / f"{name}.wav"
    if not path.exists():
        sf.write(path, tape(**how) if how else tape(name), SR, subtype="PCM_24")
    win = MainWindow(data_dir=tempfile.mkdtemp(dir=WORK))
    win._warn = lambda text: print("  warning box:", text)
    win.resize(*SIZE)
    win.show()
    plot, vp = win.plot, win.plot.viewport()
    pump()
    return path


def load(path):
    win.new_project(str(path))
    idle()


def idle():
    for _ in range(4):
        win.wait_idle()
        pump()


def grab(popups=()):
    """The window as an image, with the open menus and the mouse pointer painted on it."""
    pump()
    img = win.grab().toImage().convertToFormat(QtGui.QImage.Format.Format_RGB888)
    p = QtGui.QPainter(img)
    p.setRenderHint(QtGui.QPainter.RenderHint.Antialiasing)
    for w in popups:
        p.drawPixmap(win.mapFromGlobal(w.mapToGlobal(QtCore.QPoint(0, 0))), w.grab())
    if pressed:
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QtGui.QColor(255, 150, 30, 110))
        p.drawEllipse(ptr, 15, 15)
    over_plot = win.plot.geometry().translated(win.plot.parentWidget().mapTo(win, QtCore.QPoint(0, 0))).contains(ptr)
    cursor = win.cursors.get(plot.tool) if over_plot and plot.tool in "PZ" else None
    if cursor is not None:
        p.drawPixmap(ptr - cursor.hotSpot(), cursor.pixmap())
    else:
        p.setPen(QtGui.QPen(QtGui.QColor("black"), 1.2))
        p.setBrush(QtGui.QColor("white"))
        p.drawPolygon(QtGui.QPolygon([ptr + QtCore.QPoint(x, y) for x, y in ARROW]))
    p.end()
    return img


def pil(img, crop=None):
    if crop is not None:
        img = img.copy(crop)
    return Image.frombuffer("RGB", (img.width(), img.height()), bytes(img.constBits()), "raw", "RGB",
                            img.bytesPerLine(), 1).copy()


def save(name, im):
    OUT.mkdir(parents=True, exist_ok=True)
    # 256 colours without dithering: a third of the size, and the text stays sharp
    im.quantize(256, method=Image.Quantize.FASTOCTREE, dither=Image.Dither.NONE).save(OUT / f"{name}.png", optimize=True)
    print(f"  {name}.png  {(OUT / f'{name}.png').stat().st_size // 1024} kB")


def shot(name, crop=None, popups=(), pointer=False, marks=()):
    """A screenshot. crop: a QRect or a widget; marks: [(number, QPoint)] callouts painted on it."""
    global ptr
    if not pointer:
        keep, ptr = ptr, QtCore.QPoint(-99, -99)
    img = grab(popups)
    if not pointer:
        ptr = keep
    if marks:
        p = QtGui.QPainter(img)
        p.setRenderHint(QtGui.QPainter.RenderHint.Antialiasing)
        font = p.font()
        font.setBold(True)
        font.setPixelSize(15)
        p.setFont(font)
        for n, at in marks:
            p.setPen(QtGui.QPen(QtGui.QColor("#111111"), 2))
            p.setBrush(QtGui.QColor("#ffffff"))
            p.drawEllipse(at, 13, 13)
            p.drawText(QtCore.QRect(at.x() - 13, at.y() - 13, 26, 26), Qt.AlignmentFlag.AlignCenter, str(n))
        p.end()
    save(name, pil(img, rect(crop)))


def rect(what, pad=6):
    """A QRect in window pixels: the widget's (with a margin), the rect itself, or None."""
    if what is None or isinstance(what, QtCore.QRect):
        return what
    r = QtCore.QRect(what.mapTo(win, QtCore.QPoint(0, 0)), what.size()).adjusted(-pad, -pad, pad, pad)
    return r.intersected(win.rect())


def frame(ms=70, popups=()):
    frames.append((grab(popups), ms))


def gif(name, crop=None):
    """The frames taken so far as an animation, all on one palette so that only what moves is stored."""
    global frames
    ims = [pil(img, rect(crop)) for img, _ in frames]
    some = ims[:: max(1, len(ims) // 6)] + [ims[-1]]
    sheet = Image.new("RGB", (ims[0].width, ims[0].height * len(some)))
    for i, im in enumerate(some):
        sheet.paste(im, (0, i * ims[0].height))
    palette = sheet.quantize(255, method=Image.Quantize.FASTOCTREE, dither=Image.Dither.NONE)
    out = [im.quantize(palette=palette, dither=Image.Dither.NONE) for im in ims]
    OUT.mkdir(parents=True, exist_ok=True)
    out[0].save(OUT / f"{name}.gif", save_all=True, append_images=out[1:], duration=[ms for _, ms in frames], loop=0)
    print(f"  {name}.gif  {len(out)} frames, {(OUT / f'{name}.gif').stat().st_size // 1024} kB")
    frames = []


def glide(to, steps=9, ms=35):
    """Move the pointer to a point of the window, a frame per step; the plots see real mouse moves."""
    global ptr
    start = QtCore.QPoint(ptr)
    for i in range(1, steps + 1):
        ptr = start + (to - start) * i / steps
        QTest.mouseMove(vp, vp.mapFrom(win, ptr))
        frame(ms)


def centre(w):
    return w.mapTo(win, w.rect().center())


def tool_button(action):
    return next(w for w in action.associatedObjects() if isinstance(w, QtWidgets.QToolButton))


def button(text):
    return next(b for b in win.findChildren(QtWidgets.QPushButton) if b.text().strip("▶ ").startswith(text))


def press(w, wait=350):
    """Click a button (or the button of a toolbar action) with the pointer."""
    global pressed
    w = tool_button(w) if isinstance(w, QtGui.QAction) else w
    glide(centre(w))
    pressed = True
    frame(160)
    pressed = False
    QTest.mouseClick(w, LEFT)
    frame(wait)


def px(pl, x, y):
    """A point of a plot (seconds, Hz on the spectrogram or cents on the deviation plot) in viewport pixels."""
    y = plot.fy(y) if pl is plot.spec else y
    return plot.mapFromScene(pl.vb.mapViewToScene(QtCore.QPointF(x, float(y))))


def drag(points, mod=NOMOD, every=2, ms=45, hold=500):
    """A real mouse drag through points of the viewport; a frame every few points."""
    global ptr, pressed
    glide(vp.mapTo(win, points[0]))
    QTest.mousePress(vp, LEFT, mod, points[0])
    pressed = True
    frame(200)
    for i, q in enumerate(points[1:]):
        ev = QtGui.QMouseEvent(QtCore.QEvent.Type.MouseMove, QtCore.QPointF(q), QtCore.QPointF(vp.mapToGlobal(q)),
                               Qt.MouseButton.NoButton, LEFT, mod)
        QTest.qWait(13)  # pyqtgraph drops mouse moves faster than 100 Hz
        app.sendEvent(vp, ev)
        ptr = vp.mapTo(win, q)
        if i % every == 0:
            frame(ms)
    QTest.mouseRelease(vp, LEFT, mod, points[-1])
    pressed = False
    frame(hold)


def line(a, b, n=24):
    return [a + (b - a) * i / n for i in range(n + 1)]


def click(q, mod=NOMOD, hold=400, double=False):
    global pressed
    glide(vp.mapTo(win, q))
    pressed = True
    frame(160)
    pressed = False
    QTest.mouseClick(vp, LEFT, mod, q)
    if double:  # by hand: what QTest.mouseDClick sends is taken for a drag by pyqtgraph
        for kind, held in ((QtCore.QEvent.Type.MouseButtonDblClick, LEFT), (QtCore.QEvent.Type.MouseButtonRelease, Qt.MouseButton.NoButton)):
            app.sendEvent(vp, QtGui.QMouseEvent(kind, QtCore.QPointF(q), QtCore.QPointF(vp.mapToGlobal(q)), LEFT, held, mod))
            pump(2)
    frame(hold)


def running(ms=90):
    """Frames while a background task runs, and one once it is done."""
    while win.task is not None:
        QTest.qWait(40)
        frame(ms)
    pump()


def popup_shot(name, trigger, around=(260, 150, 260, 110), pointer=True):
    """A screenshot with the menu that `trigger` opens (and waits in, as context menus do), cut out
    with `around` pixels of the window on its left, top, right and bottom."""
    def take():
        menu = app.activePopupWidget()
        left, top, right_, bottom = around
        crop = QtCore.QRect(win.mapFromGlobal(menu.mapToGlobal(QtCore.QPoint(0, 0))), menu.size())
        shot(name, crop.adjusted(-left, -top, right_, bottom).intersected(win.rect()), popups=[menu], pointer=pointer)
        menu.close()
    QtCore.QTimer.singleShot(250, take)
    trigger()
    pump()


def right():
    """The part of the window right of the panel: toolbars, plots, status bar."""
    x = plot.parentWidget().mapTo(win, QtCore.QPoint(0, 0)).x()
    return QtCore.QRect(x, 26, SIZE[0] - x, SIZE[1] - 26)


def group(title):
    return next(g for g in win.findChildren(QtWidgets.QGroupBox) if title in g.title())


# ---------------------------------------------------------------------------------------------------
# the acts
# ---------------------------------------------------------------------------------------------------
def first():
    """Opening a file, the one-button correction, listening, moving around."""
    global ptr
    path = open_tape("tape")
    shot("start")
    load(path)
    bar, selbar = (tool_button(win.tools["T"]).parentWidget(), tool_button(win.sel_acts[0]).parentWidget())
    at = lambda w, dx=0.5, dy=0.5: w.mapTo(win, QtCore.QPoint(int(w.width() * dx), int(w.height() * dy)))  # noqa: E731
    shot("window", marks=[(1, at(button("Correct"), 0.1)), (2, at(group("1 ·"), 0.93, 0.1)), (3, at(group("2 ·"), 0.93, 0.12)),
                          (4, at(group("3 ·"), 0.93, 0.15)), (5, at(bar, 0.96)), (6, at(selbar, 0.9)),
                          (7, vp.mapTo(win, px(plot.spec, 20, 6000))), (8, vp.mapTo(win, px(plot.dev, 20, 0)) + QtCore.QPoint(0, -40)),
                          (9, at(win.statusBar(), 0.5))])
    # one click
    ptr = QtCore.QPoint(700, 500)
    frame(600)
    press(button("Correct"), 80)
    running()
    idle()
    frame(2500)
    gif("correct")
    shot("corrected")
    shot("result", QtCore.QRect(0, 24, 424, 130))
    shot("deviation", QtCore.QRect(right().x(), centre(vp).y() + 150, right().width(), SIZE[1] - centre(vp).y() - 180))
    print("  ", win.residual_label.text())

    # original / corrected
    plot.set_freq_range(14500, 20000)
    plot.zoom_to(4, 30)
    pump()
    ptr = centre(tool_button(win.corr_btn)) + QtCore.QPoint(0, 60)
    for _ in range(2):
        frame(1200)
        press(win.corr_btn, 1500)
        press(win.corr_btn, 300)
    gif("ab", right())
    win._toggle_ab(True)
    shot("corrected_view")
    win._toggle_ab(False)
    win._zoom_all()
    shot("listen", group("3 ·"))

    # moving around: select, zoom to the selection, zoom out full
    ptr = vp.mapTo(win, px(plot.spec, 6, 3000))
    frame(500)
    drag(line(px(plot.spec, 8, 3000), px(plot.spec, 13.5, 2500)))
    frame(700)
    press(win.sel_acts[-1], 1500)
    glide(vp.mapTo(win, px(plot.spec, 10, PILOT)))
    frame(1200)
    press(next(a for a in bar.actions() if a.text() == "Zoom out full"), 1500)
    gif("navigate")
    shot("selection", QtCore.QRect(right().x(), 28, right().width(), 90))
    popup_shot("scale", _axis_menu, (60, 230, 330, 130))
    win._selection_changed(None)
    plot.set_selection(None)


def _axis_menu():
    """Right-click on the frequency ruler: the scale menu."""
    global ptr
    g = plot.faxis.geometry()  # (with the grid on, its bounding rectangle covers the whole plot)
    q = plot.mapFromScene(plot.faxis.mapToScene(g.width() / 2, g.height() / 2))
    ptr = vp.mapTo(win, q)
    QTest.mouseClick(vp, Qt.MouseButton.RightButton, NOMOD, q)


def steps():
    """Step by step: the reference tones, what to correct, the stretches and their check, timing."""
    global ptr
    load(open_tape("steady"))
    ptr = QtCore.QPoint(600, 400)
    frame(500)
    press(button("Find tones"), 80)
    running()
    idle()
    frame(2500)
    gif("find_tones")
    shot("tones")
    shot("tones_table", group("1 ·"))

    # following a tone by a double click
    plot.set_freq_range(14500, 20500)
    row = next(i for i, tr in enumerate(win.state["tracks"]) if abs(tr["f0"] - PILOT2) < 50)
    win.tracks_table.selectRow(row)
    win._remove_tracks()
    pump()
    ptr = vp.mapTo(win, px(plot.spec, 3, 17000))
    frame(900)
    click(px(plot.spec, 6, PILOT2), double=True, hold=80)
    running()
    idle()
    frame(2500)
    gif("follow")
    win._zoom_all()

    # only anomalies
    press(button("Only anomalies"), 300)
    frames.clear()
    shot("anomalies")
    shot("stretches_table", group("2 ·"))
    print("  ", [(round(e["start"], 2), round(e["end"], 2), e["status"]) for e in win.state["events"]])

    # the edges of a stretch can be dragged
    end = win.state["events"][0]["end"]
    plot.zoom_to(5, 18)
    pump()
    ptr = vp.mapTo(win, px(plot.dev, 16, 12))
    frame(700)
    drag(line(px(plot.dev, end, 12), px(plot.dev, end + 2.0, 12)), hold=900)
    drag(line(px(plot.dev, end + 2.0, 12), px(plot.dev, end + 0.4, 12)), hold=1500)
    gif("edges", right())
    print("  after dragging an edge:", [(round(e["start"], 2), round(e["end"], 2)) for e in win.state["events"]],
          "selection", win.state["selection"])
    win.undo()
    win.undo()
    win._selection_changed(None)
    plot.set_selection(None)
    win._zoom_all()
    win.correct()
    idle()
    shot("anomalies_corrected")
    print("  ", win.residual_label.text())

    # timing too
    win.widgets["timing"].setChecked(True)
    pump()
    win.correct()
    idle()
    shot("timing", QtCore.QRect(0, 24, right().x(), group("2 ·").mapTo(win, QtCore.QPoint(0, 0)).y() + group("2 ·").height() - 18))
    print("  ", win.residual_label.text())

    # a tape that wobbles all the time: the anomalies are not enough
    load(open_tape("tape"))
    win.analyze()
    idle()
    win.detect()
    pump()
    shot("wobble_anomalies")
    print("  ", win.statusBar().currentMessage())
    win._flatten()
    pump()
    shot("whole")
    win._set_param("drift_s", 5.0)
    win._params_to_widgets()
    shot("keep_drift", QtCore.QRect(right().x(), centre(vp).y() + 150, right().width(), SIZE[1] - centre(vp).y() - 180))
    win._set_param("drift_s", 0.0)
    win._set_param("smooth_ms", 400.0)
    win._params_to_widgets()
    shot("smoothing", QtCore.QRect(right().x(), centre(vp).y() + 150, right().width(), SIZE[1] - centre(vp).y() - 180))

    # a tone that moves alone is not a speed error
    load(open_tape("alone", kind="steady", alone=True))
    win.correct()
    idle()
    shot("unverified")
    shot("unverified_table", QtCore.QRect(0, 24, right().x(), group("2 ·").mapTo(win, QtCore.QPoint(0, 0)).y() + group("2 ·").height() - 18))
    print("  ", win.statusBar().currentMessage(), "|", [e["status"] for e in win.state["events"]], [e["msg"] for e in win.state["events"]][:1])
    for i, tr in enumerate(win.state["tracks"]):  # tick the tone that does not move: now two references disagree
        if abs(tr["f0"] - PILOT2) < 50:
            win.tracks_table.item(i, 0).setCheckState(Qt.CheckState.Checked)
    pump()
    shot("incoherent_table", QtCore.QRect(0, 24, right().x(), group("2 ·").mapTo(win, QtCore.QPoint(0, 0)).y() + group("2 ·").height() - 18))
    print("  ", [e["status"] for e in win.state["events"]])


def wobble(k, amp):
    """The tremor of a hand: a few pixels, slowly varying."""
    return amp * (np.sin(k * 0.9) + 0.6 * np.sin(k * 2.3 + 1))


def hand():
    """Guides, grid, the pencil on both plots, the actions on a selection, by hand alone."""
    global ptr
    speed = SPEEDS["tape"]
    load(open_tape("tape"))
    win.analyze()
    idle()

    # a guide pulled out of the frequency ruler, onto where the tone should be
    plot.set_freq_range(15300, 15950)
    plot.zoom_to(4, 30)
    pump()
    g = plot.faxis.geometry()
    ruler = plot.mapFromScene(plot.faxis.mapToScene(g.width() / 2, g.height() * 0.25))
    ptr = vp.mapTo(win, ruler) + QtCore.QPoint(30, -60)
    frame(700)
    target = px(plot.spec, 9, PILOT)
    drag(line(ruler, QtCore.QPoint(target.x(), ruler.y()), 8) + line(QtCore.QPoint(target.x(), ruler.y()), target, 16), hold=900)
    for t in np.linspace(9, 12, 16):  # along the tone: the status bar gives the distance from the guide in cents
        glide(vp.mapTo(win, px(plot.spec, t, PILOT * speed(t))), 2, 60)
    frame(2000)
    gif("guide_pull", right())
    print("  guides:", win.state["guides"], "|", win.readout.text())
    win.statusBar().clearMessage()  # a message hides the readout for 8 s: longer than this script waits
    pump()
    shot("guide_readout", QtCore.QRect(0, SIZE[1] - 32, 900, 32), pointer=False)

    def guide_menu():
        global ptr
        q = px(plot.spec, 20, win.state["guides"]["f"][0])
        ptr = vp.mapTo(win, q)
        QTest.mouseClick(vp, Qt.MouseButton.RightButton, NOMOD, q)
    popup_shot("guide_menu", guide_menu, (330, 150, 60, 110))

    # the grid
    grid = next(b for b in win.findChildren(QtWidgets.QToolButton) if b.text() == "Grid")
    ptr = centre(grid)
    for key, v in (("grid_t", 2.0), ("grid_f", 100.0), ("grid_c", 5.0)):
        win._set_param(key, v)
    win._params_to_widgets()
    popup_shot("grid_menu", grid.showMenu, (330, 60, 330, 60))
    shot("grid_fixed")
    for key in ("grid_t", "grid_f", "grid_c"):
        win._set_param(key, 0.0)
    win._params_to_widgets()
    plot.set_guides({})
    win._guides_changed(dict(f=[], t=[], c=[]))

    # the pencil on the deviation plot: freehand, quantized
    win._zoom_all()
    win._flatten()
    plot.zoom_to(6, 16)
    pump()
    ptr = centre(tool_button(win.tools["T"])) + QtCore.QPoint(40, 70)
    frame(600)
    press(win.tools["P"], 500)
    cents = lambda t: float(A.cents(np.interp(t, win.t, win.e_meas)))  # noqa: E731
    drag([px(plot.dev, t, 0.55 * cents(t) + wobble(k, 0.6)) for k, t in enumerate(np.linspace(8.6, 12.9, 90))], hold=1800)
    frame(1200)
    gif("pencil_dev", right())
    shot("pencil_dev_after", right())
    print("  ", win.readout.text(), "| pieces:", [(len(p["pts"]), round(p["pts"][0][0], 2), round(p["pts"][-1][0], 2)) for p in win.state["hand"]])
    win.statusBar().clearMessage()
    pump()
    shot("pencil_readout", QtCore.QRect(0, SIZE[1] - 32, 1100, 32), pointer=False)

    # straight segments with Shift+click
    win.undo()
    pump()
    frame(600)
    shift = Qt.KeyboardModifier.ShiftModifier
    click(px(plot.dev, 8.8, 0.0), hold=500)
    for t, c in ((9.6, 22.0), (11.4, 22.0), (12.4, 0.0)):
        click(px(plot.dev, t, c), shift, hold=700)
    frame(1800)
    gif("shift_click", right())
    win._set_tool("T")

    # retouching a selection: an interference pulled the tracking away for a moment
    load(open_tape("glitch", kind="tape", glitch=17.0))
    win.correct()
    idle()
    plot.zoom_to(14.5, 19.5)
    pump()
    shot("glitch", right())
    ptr = vp.mapTo(win, px(plot.dev, 15, 8))
    frame(800)
    drag(line(px(plot.dev, 16.55, 6), px(plot.dev, 17.75, 6)), hold=900)
    press(win.sel_acts[0], 1500)  # Interpolate
    press(win.sel_acts[1], 900)  # Smooth
    press(win.sel_acts[1], 1500)
    press(button("Correct"), 80)
    running()
    idle()
    frame(2500)
    gif("retouch")
    shot("retouched", right())
    print("  ", win.residual_label.text())

    # by hand and nothing else: no tones searched for, the pilot traced on the spectrogram
    load(open_tape("tape"))
    plot.set_freq_range(15350, 15900)
    plot.zoom_to(7, 14)
    pump()
    ptr = centre(tool_button(win.tools["T"])) + QtCore.QPoint(40, 70)
    frame(600)
    press(win.tools["P"], 500)
    ts = np.linspace(7.3, 13.7, 120)
    drag([px(plot.spec, t, PILOT * speed(t)) + QtCore.QPoint(0, round(wobble(k, 1.2))) for k, t in enumerate(ts)], hold=1500)
    frame(1000)
    gif("pencil_spec", right())
    shot("pencil_spec_after")
    print("  by hand:", [(tr["f0"], tr["kind"]) for tr in win.state["tracks"]], win.readout.text())
    win.tracks_table.item(0, 1).setText(f"{PILOT:.1f}")  # the nominal frequency, typed in the table
    pump()
    win._set_tool("T")
    win.correct()
    idle()
    shot("by_hand")
    print("  ", win.residual_label.text(), [(round(e["start"], 2), round(e["end"], 2), e["status"]) for e in win.state["events"]])
    win._toggle_ab(True)
    shot("by_hand_corrected", right())
    win._toggle_ab(False)

    # the curve over the spectrogram alone
    win.widgets["dev_pane"].setChecked(False)
    pump()
    shot("no_dev")


def manual():
    """The pieces of the window, for the reference manual."""
    global ptr
    load(open_tape("tape"))
    win.correct()
    idle()
    bar, selbar = (tool_button(win.tools["T"]).parentWidget(), tool_button(win.sel_acts[0]).parentWidget())
    shot("toolbar", bar, pointer=False)
    win._selection_changed((8.0, 13.0))
    plot.set_selection((8.0, 13.0))
    shot("selbar", selbar, pointer=False)
    shot("panel", QtCore.QRect(0, 24, right().x(), SIZE[1] - 24 - 30))
    shot("plots", QtCore.QRect(right().x(), 110, right().width(), SIZE[1] - 110 - 30))
    QTest.mouseMove(vp, px(plot.spec, 12.0, PILOT * SPEEDS["tape"](12.0)))  # on the tone
    win.statusBar().clearMessage()
    pump()
    shot("status", QtCore.QRect(0, SIZE[1] - 32, 760, 32))
    win._selection_changed(None)
    plot.set_selection(None)

    # every setting: the Advanced box open, the whole panel whatever the height of the window
    more = next(b for b in win.findChildren(QtWidgets.QToolButton) if b.text() == "Advanced settings")
    more.setChecked(True)
    pump()
    inner = win.panel.widget()
    box = group("Display").parentWidget()
    top = box.mapTo(inner, QtCore.QPoint(0, 0)).y() - 2
    img = inner.grab(QtCore.QRect(0, top, inner.width(), inner.height() - top)).toImage()
    save("advanced", pil(img.convertToFormat(QtGui.QImage.Format.Format_RGB888)))
    more.setChecked(False)

    win.guide_dock.show()
    pump()
    shot("quick_guide")
    win.guide_dock.hide()

    # the menus, side by side
    menus = []
    for a in win.menuBar().actions():
        m = a.menu()
        m.popup(QtCore.QPoint(0, 0))
        pump()
        menus.append((a.text().replace("&", ""), pil(m.grab().toImage().convertToFormat(QtGui.QImage.Format.Format_RGB888))))
        m.close()
    width, height = sum(im.width + 16 for _, im in menus) + 16, max(im.height for _, im in menus) + 52
    sheet = Image.new("RGB", (width, height), "#1b1b1d")
    x = 16
    for name, im in menus:
        title = QtGui.QImage(im.width, 28, QtGui.QImage.Format.Format_RGB888)
        title.fill(QtGui.QColor("#1b1b1d"))
        q = QtGui.QPainter(title)
        q.setPen(QtGui.QColor("#d8d8d8"))
        font = q.font()
        font.setBold(True)
        q.setFont(font)
        q.drawText(title.rect().adjusted(4, 0, 0, 0), Qt.AlignmentFlag.AlignVCenter, name)
        q.end()
        sheet.paste(pil(title), (x, 8))
        sheet.paste(im, (x, 40))
        x += im.width + 16
    save("menus", sheet)


def figures():
    """The figures of the theory chapters, computed with the functions of the app."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from scipy import signal

    from deflutter import correction

    fig_dir = OUT.parent / "fig"
    fig_dir.mkdir(parents=True, exist_ok=True)
    orange, grey, blue = "#e07a00", "#888888", "#2a6fb0"
    plt.rcParams.update({"font.size": 9, "axes.spines.top": False, "axes.spines.right": False, "axes.grid": True,
                         "grid.alpha": 0.25, "figure.dpi": 150, "savefig.bbox": "tight", "lines.linewidth": 1.6})

    def done(fig, name):
        fig.savefig(fig_dir / f"{name}.png")
        plt.close(fig)
        print(f"  fig/{name}.png  {(fig_dir / f'{name}.png').stat().st_size // 1024} kB")

    # the model: ratio, observed frequency, timing error
    t = np.linspace(0, 40, 4000)
    e = SPEEDS["tape"](t) - 1
    fig, ax = plt.subplots(3, 1, figsize=(7.5, 5.2), sharex=True)
    ax[0].plot(t, 1 + e, color=orange)
    ax[0].axhline(1, color=grey, lw=0.8, ls="--")
    ax[0].set_ylabel("speed ratio r")
    ax[1].plot(t, PILOT * (1 + e), color=blue)
    ax[1].axhline(PILOT, color=grey, lw=0.8, ls="--")
    ax[1].set_ylabel("tone (Hz)")
    ax[2].plot(t, 1000 * np.cumsum(e) * (t[1] - t[0]), color="black")
    ax[2].set_ylabel("timing error (ms)")
    ax[2].set_xlabel("time (s)")
    done(fig, "model")

    # between the bins: three levels and their parabola
    n, f_true = 4096, 15631.7
    x = np.sin(2 * np.pi * f_true * np.arange(n) / SR)
    win = signal.get_window("hann", n)
    level = 20 * np.log10(np.abs(np.fft.rfft(x * win)) * 2 / win.sum() + 1e-12)
    k = int(np.argmax(level))
    a, b, c = level[k - 1:k + 2]
    delta = float(A._parabolic(a, b, c))
    df = SR / n
    fig, ax = plt.subplots(figsize=(6, 3.2))
    bins = np.arange(k - 3, k + 4)
    ax.plot(bins * df, level[bins], "o", color=grey, label="level of the bins")
    ax.plot(np.array([k - 1, k, k + 1]) * df, [a, b, c], "o", color=orange, label="the three used")
    u = np.linspace(-1.3, 1.3, 100)
    ax.plot((k + u) * df, b + 0.5 * (c - a) * u + 0.5 * (a - 2 * b + c) * u ** 2, color=orange, lw=1.2)
    ax.axvline(f_true, color="black", lw=0.9, ls="--", label=f"true frequency, {f_true:.1f} Hz")
    ax.axvline((k + delta) * df, color=orange, lw=0.9, ls=":", label=f"estimate, {(k + delta) * df:.1f} Hz")
    ax.set_ylim(b - 95, b + 6)
    ax.set_xlabel("frequency (Hz)")
    ax.set_ylabel("level (dB)")
    ax.legend(frameon=False, fontsize=8, loc="lower center")
    done(fig, "peak")

    # detection by hysteresis, and the profile
    dt = 512 / SR
    t = np.arange(0, 12, dt)
    rng = np.random.default_rng(3)
    e = -0.02 * np.exp(-0.5 * ((t - 6) / 0.8) ** 2) + signal.sosfiltfilt(
        signal.butter(2, 8, fs=1 / dt, output="sos"), 3e-4 * rng.standard_normal(len(t)))
    on, off = A.thresholds(e)
    roll = 0.15
    (s0, s1), = A.detect_events(t, e, on, off, 0.1, 0.3, roll)
    tt, ee = A.fit_profile(t, e, s0, s1, roll, 4096 / (2 * np.pi * SR))
    fig, ax = plt.subplots(2, 1, figsize=(7.5, 4.6), sharex=True)
    ax[0].plot(t, A.cents(np.abs(e)), color="black", lw=1.1)
    for level_, name, style in ((on, "trigger", "--"), (off, "release", ":")):
        ax[0].axhline(A.cents(level_), color=blue, ls=style, lw=1, label=name)
    ax[0].set_ylabel("|e| (cents)")
    ax[0].set_yscale("log")
    ax[0].legend(frameon=False, fontsize=8, loc="upper right")
    ax[1].plot(t, A.cents(e), color=grey, lw=1.1, label="measured")
    ax[1].plot(tt, A.cents(ee), color=orange, label="correction profile")
    ax[1].set_ylabel("e (cents)")
    ax[1].set_xlabel("time (s)")
    ax[1].legend(frameon=False, fontsize=8, loc="lower right")
    for axis in ax:
        axis.axvspan(s0, s1, color=orange, alpha=0.12, lw=0)
        axis.axvspan(s0, s0 + roll, color=orange, alpha=0.18, lw=0)
        axis.axvspan(s1 - roll, s1, color=orange, alpha=0.18, lw=0)
    done(fig, "detection")

    # the frequency mapping of one frame and the regions of its peaks
    n, r = 1024, 1.06
    x = sum(amp * np.sin(2 * np.pi * f * np.arange(n) / n + ph) for f, amp, ph in ((40.3, 1, 0), (61.8, 0.5, 1), (90.4, 0.25, 2)))
    mag = np.abs(np.fft.rfft(x * signal.get_window("hann", n))) / (n / 4)
    k = np.arange(len(mag))
    out = np.interp(k * r, k, mag, right=0.0)
    peaks = np.flatnonzero((out[1:-1] > out[:-2]) & (out[1:-1] >= out[2:]) & (out[1:-1] > 0.02)) + 1
    fig, ax = plt.subplots(figsize=(7.5, 3.2))
    db = lambda v: 20 * np.log10(v + 1e-6)  # noqa: E731
    ax.plot(k, db(mag), color=grey, label="input frame")
    ax.plot(k, db(out), color=orange, label="output frame: the input read at k · r")
    ax.plot(peaks, db(out[peaks]), "v", color=orange, ms=6, label="peaks: their phase is propagated")
    for edge in (peaks[:-1] + peaks[1:]) / 2:
        ax.axvline(edge, color="black", lw=0.8, ls=":")
    ax.set_xlim(20, 110)
    ax.set_ylim(-70, 32)
    ax.set_xlabel("bin")
    ax.set_ylabel("magnitude (dB)")
    ax.legend(frameon=False, fontsize=8, loc="upper right")
    done(fig, "vocoder")

    # the phase offset is faded out after a stretch
    tc = np.arange(0, 8, 512 / SR)
    keep = correction._keep_curve(tc, [(2.0, 5.0)], 1.0)
    g = np.zeros(len(tc))
    for i, kappa in enumerate(keep):  # what the recursion does: the offset is scaled frame after frame
        g[i] = kappa if i == 0 or g[i - 1] == 0 else g[i - 1] * kappa
    fig, ax = plt.subplots(figsize=(7.5, 2.4))
    ax.plot(tc, g, color=orange)
    ax.axvspan(2, 5, color=orange, alpha=0.12, lw=0)
    ax.text(3.5, 0.5, "stretch", ha="center", color=orange)
    ax.text(5.55, 0.62, "resync", color=grey)
    ax.text(0.9, 0.08, "output = input", ha="center", color=grey)
    ax.text(7.1, 0.08, "output = input", ha="center", color=grey)
    ax.set_xlabel("time (s)")
    ax.set_ylabel("phase offset kept")
    done(fig, "resync")

    # varispeed: the time map and the kernel
    knots = np.linspace(0, 4 * SR, 400)
    ratio = 1 + 0.02 * bump(knots / SR, 1, 3, 0.6)
    tau = np.concatenate(([0.0], np.cumsum(np.diff(knots) * (ratio[1:] + ratio[:-1]) / 2)))
    m = np.arange(0, tau[-1], 100.0)
    i = np.clip(np.searchsorted(tau, m, side="right") - 1, 0, len(knots) - 2)
    c = m - tau[i]
    slope = (ratio[i + 1] - ratio[i]) / (knots[i + 1] - knots[i])
    pos = knots[i] + 2 * c / (ratio[i] + np.sqrt(ratio[i] ** 2 + 2 * slope * c))
    fig, ax = plt.subplots(1, 3, figsize=(9.5, 2.9))
    ax[0].plot(m / SR, m / SR, color=grey, ls="--", lw=1, label="ratio 1")
    ax[0].plot(m / SR, (m + 20 * (pos - m)) / SR, color=orange, label="time map")
    ax[0].set_xlabel("output time (s)")
    ax[0].set_ylabel("input time read (s)")
    ax[0].legend(frameon=False, fontsize=8)
    zeros, beta = 32, 10.0
    kaiser = lambda u: np.where(np.abs(u) < zeros, np.sinc(u) * np.i0(beta * np.sqrt(np.clip(1 - (u / zeros) ** 2, 0, 1))) / np.i0(beta), 0.0)  # noqa: E731
    over = 16  # the kernel is continuous: sampled finely here, to show it and its response past Nyquist
    for fc, color, name in ((1.0, grey, "ratio 1"), (0.8, orange, "sped up by 25 %")):
        j = np.arange(-int(zeros / fc) * over, int(zeros / fc) * over + 1) / over
        h = kaiser(j * fc) * fc
        ax[1].plot(j, h, color=color, lw=1.1, label=name)
        w, resp = signal.freqz(h / over, worN=1 << 15)
        ax[2].plot(w / np.pi * over, 20 * np.log10(np.abs(resp) + 1e-9), color=color, lw=1.1, label=name)
    ax[1].set_xlim(-9, 9)
    ax[1].set_xlabel("input sample")
    ax[1].set_ylabel("kernel")
    ax[1].legend(frameon=False, fontsize=7, loc="upper right")
    ax[2].set_xlim(0, 2)
    ax[2].set_ylim(-140, 5)
    ax[2].axvline(1, color="black", lw=0.8, ls=":")
    ax[2].set_xlabel("frequency / Nyquist")
    ax[2].set_ylabel("response (dB)")
    fig.tight_layout()
    done(fig, "varispeed")


def tapes():
    """The demo recordings of the tutorial, written to demo/ (git-ignored)."""
    demo = WORK.parent.parent / "demo"
    demo.mkdir(exist_ok=True)
    for name, how in (("tape", {}), ("steady", {}), ("alone", dict(kind="steady", alone=True)), ("glitch", dict(kind="tape", glitch=17.0))):
        sf.write(demo / f"{name}.wav", tape(**how) if how else tape(name), SR, subtype="PCM_24")
        print(f"  demo/{name}.wav")


ACTS = dict(first=first, steps=steps, hand=hand, manual=manual, figures=figures)

if __name__ == "__main__":
    pg.setConfigOptions(antialias=True)
    QtCore.QLocale.setDefault(QtCore.QLocale.c())
    app = QtWidgets.QApplication(sys.argv[:1])
    for act in sys.argv[1:] or ACTS:
        print(act)
        dict(ACTS, tapes=tapes)[act]()
    if win is not None:
        win.close()
    shutil.rmtree(WORK, ignore_errors=True)
