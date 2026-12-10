"""Spectrogram and deviation plots (pyqtgraph), driven by the tools of the toolbar.

Left button, by tool: T drags a time selection (drag its edges to adjust it); P traces the curve by hand
(drag: freehand, click: one point); G pans; Z zooms into the dragged rectangle, a click zooms in,
Alt+click out. With every tool, middle-drag pans, right-drag or the wheel zooms (over an axis: that
axis only); with T a double-click on the spectrogram adds a reference there.
The axes work like the rulers of an image editor: a left-drag that starts on one pulls a guide line
into the plot. They also carry the grid, whose spacing can be fixed on each axis. The frequency axis
can be linear, log or mel.
"""
import numpy as np
import pyqtgraph as pg
from PySide6 import QtCore, QtWidgets

from .analysis import cents, pencil_step, quantize

ORANGE = (255, 150, 30)
GUIDE = (0, 220, 255)
YELLOW = (255, 225, 77)  # drawn by hand
SNAP_PX = 8
SEL_BRUSH = (90, 170, 255, 45)

# frequency scales: Hz -> plot y coordinate, and back
SCALES = {
    "linear": (lambda f: np.asarray(f, float), lambda y: np.asarray(y, float)),
    "log": (lambda f: np.log10(np.maximum(f, 1.0)), lambda y: 10.0 ** np.asarray(y, float)),
    "mel": (lambda f: 2595 * np.log10(1 + np.asarray(f, float) / 700),
            lambda y: 700 * (10 ** (np.asarray(y, float) / 2595) - 1)),
}


def _hz(f):
    return f"{f / 1000:g}k" if f >= 1000 else f"{f:g}"


class GuideAxis(pg.AxisItem):
    """An axis that is also a ruler: a left-drag starting on it pulls a guide into the plot. It carries
    the grid as well: `step` fixes the spacing of its lines (in the units of the axis), 0 leaves it
    automatic."""
    sigPull = QtCore.Signal(object, bool)  # scene position, drag finished
    step = 0.0

    def _inside(self, pos):
        """With the grid on, an axis covers its whole plot: what happens in there belongs to the plot."""
        return self.linkedView().sceneBoundingRect().contains(pos)

    def mouseDragEvent(self, ev):
        if self._inside(ev.buttonDownScenePos()):
            return ev.ignore()
        if ev.button() != QtCore.Qt.MouseButton.LeftButton:
            return super().mouseDragEvent(ev)  # middle: pan this axis, right: zoom it
        ev.accept()
        self.sigPull.emit(ev.scenePos(), ev.isFinish())

    def fixed(self, lo, hi, size):
        """The multiples of the fixed step between lo and hi. None without a step, or when its lines
        would be under 4 pixels apart: then the ticks are the automatic ones."""
        if not self.step or (hi - lo) / self.step > max(size, 1) / 4:
            return None
        return np.arange(np.ceil(lo / self.step), np.floor(hi / self.step) + 1) * self.step

    def tickValues(self, minVal, maxVal, size):
        v = self.fixed(*sorted((minVal, maxVal)), size)
        if v is None or not len(v):
            return super().tickValues(minVal, maxVal, size)
        room = 70 if self.orientation == "bottom" else 24  # pixels a label needs
        k = max(1, int(np.ceil(len(v) * room / max(size, 1))))
        labelled = np.rint(v / self.step) % k == 0  # the first level always gets its labels
        return [(k * self.step, v[labelled].tolist()), (self.step, v[~labelled].tolist())]


class FreqAxis(GuideAxis):
    """Left axis labelled in Hz whatever the scale. Log/mel ticks sit on round 1-2-5 frequencies or,
    zoomed in where there are too few of those, on round steps in Hz; with a fixed step, on its
    multiples."""

    sigScale = QtCore.Signal(str)  # scale chosen from the right-click menu

    def __init__(self):
        super().__init__("left")
        self.fscale = "log"  # (AxisItem already uses self.scale)

    def mouseClickEvent(self, ev):
        if ev.button() != QtCore.Qt.MouseButton.RightButton or self._inside(ev.scenePos()):
            return super().mouseClickEvent(ev)
        ev.accept()
        menu = QtWidgets.QMenu()
        for name in SCALES:
            menu.addAction(name).setEnabled(name != self.fscale)
        chosen = menu.exec(ev.screenPos().toPoint())
        if chosen:
            self.sigScale.emit(chosen.text())

    def tickValues(self, minVal, maxVal, size):
        if self.fscale == "linear":
            return super().tickValues(minVal, maxVal, size)
        fwd, inv = SCALES[self.fscale]
        lo, hi = sorted((minVal, maxVal))
        f = self.fixed(float(inv(lo)), float(inv(hi)), size)
        if f is None:
            f = np.array([m * 10.0 ** e for e in range(1, 6) for m in (1, 2, 5)])
            f = f[(f >= inv(lo)) & (f <= inv(hi))]
            if len(f) < 3:  # zoomed in on a tone, which is where one draws: about eight round steps
                step = pencil_step((inv(hi) - inv(lo)) / 80)
                f = np.arange(np.ceil(inv(lo) / step), np.floor(inv(hi) / step) + 1) * step
        ticks, rest, gap = [], [], (hi - lo) / 12  # a tick that would crowd the previous one gets no label
        for y in fwd(f):
            (ticks if not ticks or y - ticks[-1] >= gap else rest).append(float(y))
        return [(1.0, ticks)] + ([(1.0, rest)] if self.step else [])

    def tickStrings(self, values, scale, spacing):
        return [_hz(float(SCALES[self.fscale][1](v))) for v in values]


class SelectViewBox(pg.ViewBox):
    """A plot area whose left button does what the current tool says (see the module docstring)."""
    sigSelect = QtCore.Signal(float, float, bool)  # t0, t1, drag finished
    sigDoubleClick = QtCore.Signal(float, float)  # view coordinates
    sigStroke = QtCore.Signal(object, bool, bool)  # pencil: view position, stroke finished, Shift held
    tool = "T"

    def set_tool(self, tool):
        self.tool = tool  # G and Z are the ViewBox's own left-button modes: pan, and zoom to a rectangle
        self.setMouseMode(self.RectMode if tool == "Z" else self.PanMode)

    def mouseDragEvent(self, ev, axis=None):
        if axis is not None or ev.button() != QtCore.Qt.MouseButton.LeftButton or self.tool in "GZ":
            return super().mouseDragEvent(ev, axis)
        ev.accept()
        if self.tool == "P":
            shift = bool(ev.modifiers() & QtCore.Qt.KeyboardModifier.ShiftModifier)
            if ev.isStart():
                self.sigStroke.emit(self.mapSceneToView(ev.buttonDownScenePos()), False, shift)
            return self.sigStroke.emit(self.mapSceneToView(ev.scenePos()), ev.isFinish(), shift)
        x0 = self.mapSceneToView(ev.buttonDownScenePos()).x()
        x1 = self.mapSceneToView(ev.scenePos()).x()
        self.sigSelect.emit(min(x0, x1), max(x0, x1), ev.isFinish())

    def mouseClickEvent(self, ev):
        if ev.button() != QtCore.Qt.MouseButton.LeftButton or self.tool == "G":
            return super().mouseClickEvent(ev)
        p, mods = self.mapSceneToView(ev.scenePos()), ev.modifiers()
        ev.accept()
        if self.tool == "P":
            if not ev.double():  # (the first click of a double-click has already drawn its point)
                self.sigStroke.emit(p, True, bool(mods & QtCore.Qt.KeyboardModifier.ShiftModifier))
        elif self.tool == "Z":
            self.scaleBy((2, 1) if mods & QtCore.Qt.KeyboardModifier.AltModifier else (0.5, 1), center=p)
        elif ev.double():
            self.sigDoubleClick.emit(p.x(), p.y())


class EdgeRegion(pg.LinearRegionItem):
    """Region with draggable edges whose body lets drags through, so a new selection can start inside."""

    def mouseDragEvent(self, ev):
        pass  # not accepted: the ViewBox below receives the drag

    def hoverEvent(self, ev):
        pass


def _curve(color, width=1, style=QtCore.Qt.PenStyle.SolidLine):
    return pg.PlotDataItem(pen=pg.mkPen(color, width=width, style=style), connect="finite")


class PlotView(pg.GraphicsLayoutWidget):
    selectionChanged = QtCore.Signal(object)  # (t0, t1) when a drag/edge move finishes
    referenceRequested = QtCore.Signal(float, float)  # time s, frequency Hz
    eventEdited = QtCore.Signal(int, float, float)  # index, start, end
    cursorInfo = QtCore.Signal(str)
    guidesChanged = QtCore.Signal(object)  # dict(f=[Hz], t=[s], c=[cents]) after a guide is added, moved or removed
    guideAsF0 = QtCore.Signal(float)  # "use this frequency guide as a nominal frequency"
    strokeDrawn = QtCore.Signal(str, object, bool)  # pencil: "spec" | "dev", [[s, Hz | cents]], Shift held

    def __init__(self):
        super().__init__()
        self.setBackground("#1b1b1d")
        self.faxis, self.caxis = FreqAxis(), GuideAxis("left")
        axes = [{"left": self.faxis, "bottom": GuideAxis("bottom")}, {"left": self.caxis, "bottom": GuideAxis("bottom")}]
        self.spec = self.addPlot(row=0, col=0, viewBox=SelectViewBox(), axisItems=axes[0])
        self.dev = self.addPlot(row=1, col=0, viewBox=SelectViewBox(), axisItems=axes[1])
        self.ci.layout.setRowStretchFactor(0, 3)
        self.ci.layout.setRowStretchFactor(1, 2)
        self.dev.setXLink(self.spec)
        for ax in (self.faxis, self.caxis):
            ax.setWidth(60)  # one width for both rulers, so that a time sits at the same pixel in both plots
        self.spec.setLabel("left", "Frequency (Hz)")
        self.dev.setLabel("left", "Deviation (cents)")
        self.dev.setLabel("bottom", "Time", units="s")
        self.spec.getAxis("bottom").setStyle(showValues=False)  # the deviation plot below carries the time axis
        self.dev.vb.setAutoVisible(y=True)  # the cents fit what is in view: zooming in on time lets one draw finer
        self.guides = []  # dict(kind "f" | "t" | "c", value Hz | s | cents, lines: one per plot it shows in)
        self._pull = None  # the guide being dragged out of a ruler
        self.tool, self.snap, self.grid_snap, self.quantize = "T", True, False, True
        self.min_step = 0.0  # seconds between two values of the curves: the pencil draws no finer
        self._pts = []  # the pencil stroke under way, as drawn: [(s, Hz | cents)]
        self._ink = [_curve(YELLOW, 2) for _ in range(2)]  # ... and as it will be kept
        for i, (p, ink) in enumerate(zip((self.spec, self.dev), self._ink)):
            p.hideButtons()
            p.setMenuEnabled(False)
            p.vb.sigSelect.connect(self._dragged)
            p.vb.sigStroke.connect(lambda pos, done, shift, i=i: self._inked(i, pos, done, shift))
            p.addItem(ink, ignoreBounds=True)
            ink.setZValue(30)
        self.spec.vb.sigDoubleClick.connect(self._double_clicked)
        self.faxis.sigPull.connect(lambda pos, done: self._pulled("f", pos, done))
        self.caxis.sigPull.connect(lambda pos, done: self._pulled("c", pos, done))
        for ax in axes:
            ax["bottom"].sigPull.connect(lambda pos, done: self._pulled("t", pos, done))
        self.img = pg.ImageItem(axisOrder="col-major")
        self.img.setColorMap(pg.colormap.get("inferno"))
        self.spec.addItem(self.img)
        self.sel = [EdgeRegion(brush=SEL_BRUSH, hoverBrush=SEL_BRUSH) for _ in range(2)]
        for p, r in zip((self.spec, self.dev), self.sel):
            p.addItem(r)
            r.setZValue(10)
            r.hide()
            r.sigRegionChanged.connect(self._sync_selection)
            r.sigRegionChangeFinished.connect(self._selection_edited)
        self.heads = [pg.InfiniteLine(angle=90, pen=pg.mkPen("w", width=1)) for _ in range(2)]
        for p, h in zip((self.spec, self.dev), self.heads):
            p.addItem(h)
            h.setZValue(20)
            h.hide()
        self._dyn = []  # overlay items rebuilt on every refresh: (plot, item)
        self._event_items = []
        self._data = None
        self.fscale = "log"  # (QGraphicsView already has a scale() method)
        self.duration = 1.0
        self.set_grid(True)
        legend = (("#ffffff", "measured"), ("#ff961e", "correction"), ("#ffe14d", "drawn by hand"),
                  ("#5ae678", "left after correction"))
        self.dev.setTitle(" &nbsp; ".join(f"<span style='color:{c}'>▬</span> {name}" for c, name in legend),
                          size="8pt", color="#aaa", justify="left")
        self.scene().sigMouseMoved.connect(self._mouse_moved)

    # ---- spectrogram
    def set_spectrogram(self, times, freqs, db, scale, dyn_range):
        """Show a spectrogram (frames x bins, dB) on a 'linear', 'log' or 'mel' frequency axis.

        Every item on this plot lives in the scale's y coordinate (self.fy converts Hz). For log/mel
        the bins are regrouped into rows uniformly spaced on that scale, keeping the max of the bins
        in each row so that narrow tonal lines survive where many bins share one row.
        """
        self._data, self.fscale = (times, freqs, db), scale
        self.faxis.fscale = scale
        fwd, inv = SCALES[scale]
        hop = times[1] - times[0] if len(times) > 1 else 0.0
        x0, w = times[0] - hop / 2, times[-1] - times[0] + hop
        if scale == "linear":
            img, y0, h = db.astype(np.float32), freqs[0], freqs[-1] - freqs[0]
        else:
            lo = max(freqs[1], 10.0) if scale == "log" else freqs[0]
            edges = inv(np.linspace(fwd(lo), fwd(freqs[-1]), 2049))
            starts = np.minimum(np.searchsorted(freqs, edges[:-1]), len(freqs) - 1)
            img = np.maximum.reduceat(db.astype(np.float32), starts, axis=1)
            y0, h = float(fwd(lo)), float(fwd(freqs[-1]) - fwd(lo))
        self.faxis.picture = None  # ticks depend on the scale
        self.faxis.update()
        top = float(np.percentile(img, 99.9))
        self.img.setImage(img, autoLevels=False, levels=(top - dyn_range, top))
        self.img.setRect(QtCore.QRectF(x0, y0, w, h))
        self.spec.vb.setLimits(xMin=0, xMax=self.duration, yMin=y0, yMax=y0 + h)
        self.dev.vb.setLimits(xMin=0, xMax=self.duration)
        for g in self.guides:  # frequency guides live in the scale's y coordinate
            self._place(g)

    def reset_view(self, duration, fmin, fmax):
        self.duration = duration
        self.spec.vb.setLimits(xMin=0, xMax=duration)
        self.spec.setXRange(0, duration, padding=0)
        self.set_freq_range(fmin, fmax)
        self.dev.enableAutoRange(axis="y")

    def fy(self, f):
        """Hz -> y coordinate of the spectrogram plot."""
        return SCALES[self.fscale][0](f)

    def hz(self, y):
        """y coordinate of the spectrogram plot -> Hz."""
        return float(SCALES[self.fscale][1](y))

    def set_freq_range(self, fmin, fmax):
        self.spec.setYRange(float(self.fy(max(fmin, 10.0))), float(self.fy(fmax)), padding=0)

    def zoom_to(self, t0, t1):
        self.spec.setXRange(t0, t1, padding=0.02)

    # ---- tools, grid, panes
    def set_tool(self, tool, cursor):
        """T select, P pencil, G grab, Z zoom. The pencil draws along guides and across the edges of
        the stretches: it does not move them."""
        self.tool = tool
        for plot in (self.spec, self.dev):
            plot.vb.set_tool(tool)
            plot.vb.setCursor(cursor)
        self._movable()

    def _movable(self):
        lines = [ln for g in self.guides for ln in g["lines"]]
        for item in lines + self.sel + [it for _, it in self._event_items if isinstance(it, EdgeRegion)]:
            item.setMovable(self.tool != "P")

    def set_grid(self, on, t=0.0, f=0.0, c=0.0):
        """Grid lines on both plots, at the ticks of the axes; t, f, c fix their spacing in seconds, Hz
        and cents (0: automatic)."""
        self.grid_on = on
        for plot in (self.spec, self.dev):
            plot.showGrid(x=on, y=on, alpha=0.3)
            plot.getAxis("bottom").step = t
        self.faxis.step, self.caxis.step = f, c
        for plot in (self.spec, self.dev):
            for name in ("left", "bottom"):
                plot.getAxis(name).picture = None
                plot.getAxis(name).update()

    def show_dev(self, on):
        """Show or hide the deviation plot; without it the spectrogram carries the time axis."""
        if on != self.dev.isVisible():
            self.dev.setVisible(on)
            (self.ci.addItem(self.dev, row=1, col=0) if on else self.ci.removeItem(self.dev))
            self.spec.getAxis("bottom").setStyle(showValues=not on)

    def _grid_lines(self, kind):
        """Where the grid lines of an axis are now ("t" seconds, "f" spectrogram y, "c" cents)."""
        ax = dict(t=self.spec.getAxis("bottom"), f=self.faxis, c=self.caxis)[kind]
        size = ax.geometry().width() if kind == "t" else ax.geometry().height()
        return [v for _, level in ax.tickValues(*ax.range, size) for v in level]

    def pencil_step(self):
        """Seconds between two points of the pencil at this zoom (see analysis.pencil_step)."""
        px = self.spec.vb.viewPixelSize()[0]
        if not self.quantize:
            return max(px, self.min_step)
        return pencil_step(px, self.min_step, self.spec.getAxis("bottom").step)

    def _inked(self, i, pos, finished, shift):
        """One more point of a pencil stroke on plot i. The stroke is shown as it will be kept (one point
        per step); the rest of the app hears of it once, on release."""
        x = float(np.clip(pos.x(), 0, self.duration))
        y = self._snap("fc"[i], pos.y())
        self._pts.append((x if self._pts else self._snap("t", x), self.hz(y) if i == 0 else y))
        pts = quantize(self._pts, self.pencil_step())
        pts[:, 0] = np.clip(pts[:, 0], 0, self.duration)
        self._ink[i].setData(pts[:, 0], self.fy(pts[:, 1]) if i == 0 else pts[:, 1])
        if finished:
            self._pts = []
            self._ink[i].setData([], [])
            self.strokeDrawn.emit(("spec", "dev")[i], pts.tolist(), shift)

    # ---- overlays
    def set_curves(self, tracks, t=None, combined=None, thresholds=None, profiles=(), residual=None,
                   show_tracks=True, hand=()):
        """tracks: [dict(f_obs, f0, color, enabled, e)] on time grid t (e = relative deviation).
        combined / residual: relative deviation curves; thresholds: (on, off); profiles: [(t, e)];
        hand: the pieces drawn by hand (see analysis.hand_curve), shown with their points on the
        deviation plot and over every enabled reference.
        show_tracks=False draws only the nominal f0 lines on the spectrogram (corrected view)."""
        for plot, item in self._dyn:
            plot.removeItem(item)
        self._dyn = []

        def add(plot, item, x, y):
            plot.addItem(item)  # clip/downsample only once the item has its ViewBox
            item.setDownsampling(auto=True, method="peak")
            item.setClipToView(True)
            item.setData(x, y)
            self._dyn.append((plot, item))

        for tr in tracks:
            style = QtCore.Qt.PenStyle.SolidLine if tr["enabled"] else QtCore.Qt.PenStyle.DotLine
            if show_tracks and np.isfinite(tr["f_obs"]).any():
                add(self.spec, _curve(tr["color"], 2 if tr["enabled"] else 1, style), t, self.fy(tr["f_obs"]))
            add(self.spec, _curve(tr["color"], 1, QtCore.Qt.PenStyle.DashLine), t[[0, -1]], self.fy([tr["f0"]] * 2))
            if tr["enabled"]:
                add(self.dev, _curve(tr["color"]), t, cents(tr["e"]))
        if combined is not None:
            add(self.dev, _curve("w", 2), t, cents(combined))
        if thresholds is not None:
            for v in (thresholds[0], -thresholds[0], thresholds[1], -thresholds[1]):
                line = pg.InfiniteLine(cents(v), angle=0, pen=pg.mkPen((160, 160, 160), style=QtCore.Qt.PenStyle.DashLine))
                self.dev.addItem(line)
                self._dyn.append((self.dev, line))
        for tt, ee in profiles:
            add(self.dev, _curve(ORANGE, 3), tt, cents(ee))
        if residual is not None:
            add(self.dev, _curve((90, 230, 120), 2), t, cents(residual))
        # ponytail: one item per piece, and no dots past 3000 points: fine for what a hand draws
        dots = dict(symbol="o", symbolSize=5, symbolBrush=YELLOW, symbolPen=None) if sum(
            len(p["pts"]) for p in hand) <= 3000 else {}
        f0s = {tr["f0"] for tr in tracks if tr["enabled"]}
        for p in hand:
            x, e = np.array(p["pts"], float).T
            lines = [(self.dev, cents(e))]
            if show_tracks:
                lines += [(self.spec, self.fy(f0 * (1 + e))) for f0 in f0s | ({p["f0"]} if p.get("f0") else set())]
            for plot, y in lines:
                item = pg.PlotDataItem(x, y, pen=pg.mkPen(YELLOW, width=2), **dots)
                item.setZValue(6)
                plot.addItem(item)
                self._dyn.append((plot, item))

    # ---- guides
    def set_guides(self, guides):
        """guides: dict(f=[Hz], t=[s], c=[cents])."""
        for g in list(self.guides):
            self._remove_guide(g)
        for kind in "ftc":
            for v in guides.get(kind, []):
                self._add_guide(kind, v)

    def _add_guide(self, kind, value):
        opts = dict(movable=self.tool != "P", pen=pg.mkPen(GUIDE, style=QtCore.Qt.PenStyle.DashLine),
                    hoverPen=pg.mkPen(GUIDE, width=2))
        label = dict(label="", labelOpts=dict(position=0.96, color=GUIDE, fill=(0, 0, 0, 160)))
        if kind == "t":  # a time guide crosses both plots
            plots = (self.spec, self.dev)
            lines = [pg.InfiniteLine(angle=90, **opts, **label), pg.InfiniteLine(angle=90, **opts)]
        else:  # label left-aligned at the left edge, above the line (below it near the top)
            label["labelOpts"].update(position=0.01, anchors=[(0, 0), (0, 1)])
            plots = (self.spec,) if kind == "f" else (self.dev,)
            lines = [pg.InfiniteLine(angle=0, **opts, **label)]
        g = dict(kind=kind, value=float(value), lines=lines, plots=plots)
        for plot, ln in zip(plots, lines):
            ln.setZValue(25)
            plot.addItem(ln, ignoreBounds=True)
            ln.sigPositionChanged.connect(lambda ln, g=g: self._guide_moved(g, ln))
            ln.sigPositionChangeFinished.connect(lambda _, g=g: self._guide_dropped(g))
            ln.sigClicked.connect(lambda _, ev, g=g: self._guide_clicked(g, ev))
        self.guides.append(g)
        self._place(g)
        return g

    def _remove_guide(self, g):
        self.guides.remove(g)
        for plot, ln in zip(g["plots"], g["lines"]):
            plot.removeItem(ln)

    def _place(self, g):
        """Put the lines of guide g at its value and refresh its label."""
        v = float(self.fy(g["value"])) if g["kind"] == "f" else g["value"]
        for ln in g["lines"]:
            ln.blockSignals(True)
            ln.setValue(v)
            ln.blockSignals(False)
        text = dict(f="{:.1f} Hz", t="{:.3f} s", c="{:+.1f} cents")[g["kind"]]
        g["lines"][0].label.setFormat(text.format(g["value"]))

    def _guide_moved(self, g, ln):
        g["value"] = self.hz(ln.value()) if g["kind"] == "f" else float(ln.value())
        self._place(g)

    def _guide_dropped(self, g):
        (x0, x1), (y0, y1) = g["plots"][0].vb.viewRange()
        lo, hi = (x0, x1) if g["kind"] == "t" else (y0, y1)
        if not lo <= g["lines"][0].value() <= hi:  # dragged off the plot: gone, as in an image editor
            self.guides.remove(g)
            QtCore.QTimer.singleShot(0, lambda: [pl.removeItem(ln) for pl, ln in zip(g["plots"], g["lines"])])
        self._guides_edited()

    def _guides_edited(self):
        self.guidesChanged.emit({k: sorted(g["value"] for g in self.guides if g["kind"] == k) for k in "ftc"})

    def _guide_clicked(self, g, ev):
        if ev.button() != QtCore.Qt.MouseButton.RightButton:
            return
        ev.accept()
        menu = QtWidgets.QMenu()
        use = menu.addAction("Use as nominal frequency (f0) of the nearest reference") if g["kind"] == "f" else None
        remove = menu.addAction("Remove guide")
        chosen = menu.exec(ev.screenPos().toPoint())
        if chosen is remove:
            self._remove_guide(g)
            self._guides_edited()
        elif chosen is not None and chosen is use:
            self.guideAsF0.emit(g["value"])

    def _pulled(self, kind, pos, finished):
        """A drag that started on a ruler: the new guide follows the mouse, and stays if dropped on a plot."""
        plots = (self.dev,) if kind == "c" else (self.spec, self.dev) if kind == "t" else (self.spec,)
        p = plots[0].vb.mapSceneToView(pos)
        value = self.hz(p.y()) if kind == "f" else p.y() if kind == "c" else p.x()
        if self._pull is None:
            self._pull = self._add_guide(kind, value)
        self._pull["value"] = float(value)
        self._place(self._pull)
        if finished:
            if not any(pl.isVisible() and pl.vb.sceneBoundingRect().contains(pos) for pl in plots):
                self._remove_guide(self._pull)
            self._pull = None
            self._guides_edited()

    def _snap(self, kind, v):
        """v (seconds for "t", spectrogram y for "f", cents for "c") moved onto the nearest guide within
        SNAP_PX pixels, or grid line if the grid snaps too. As it is when Snap is off."""
        if not self.snap:
            return v
        near = [g["lines"][0].value() for g in self.guides if g["kind"] == kind]
        if self.grid_snap and self.grid_on:
            near += self._grid_lines(kind)
        if near:
            n = min(near, key=lambda u: abs(u - v))
            if abs(n - v) <= SNAP_PX * (self.dev if kind == "c" else self.spec).vb.viewPixelSize()[kind != "t"]:
                return n
        return v

    def set_events(self, events):
        """events: [(start, end, enabled)]. Editable (edge-drag) in the deviation plot, shaded on the
        spectrogram."""
        for plot, item in self._event_items:
            plot.removeItem(item)
        self._event_items = []
        for i, (s, e, on) in enumerate(events):
            alpha = 24 if on else 9
            shade = pg.LinearRegionItem((s, e), movable=False, brush=(*ORANGE, alpha // 3), pen=pg.mkPen(None))
            edit = EdgeRegion((s, e), brush=(*ORANGE, alpha), hoverBrush=(*ORANGE, alpha), pen=pg.mkPen(ORANGE))
            edit.sigRegionChangeFinished.connect(
                lambda r, i=i: self.eventEdited.emit(i, *(self._snap("t", v) for v in r.getRegion())))
            for plot, item in ((self.spec, shade), (self.dev, edit)):
                item.setZValue(5)
                plot.addItem(item)
                self._event_items.append((plot, item))
        self._movable()

    # ---- selection and playhead
    def set_selection(self, span):
        for r in self.sel:
            r.blockSignals(True)
            if span is None:
                r.hide()
            else:
                r.setRegion(span)
                r.show()
            r.blockSignals(False)

    def set_playhead(self, t):
        for h in self.heads:
            h.setVisible(t is not None)
            if t is not None:
                h.setValue(t)

    def _dragged(self, t0, t1, finished):
        span = (max(self._snap("t", t0), 0.0), min(self._snap("t", t1), self.duration))
        self.set_selection(span)
        if finished:
            self.selectionChanged.emit(span)

    def _sync_selection(self, region):
        other = self.sel[1] if region is self.sel[0] else self.sel[0]
        other.blockSignals(True)
        other.setRegion(region.getRegion())
        other.blockSignals(False)

    def _selection_edited(self, region):
        t0, t1 = (self._snap("t", v) for v in region.getRegion())
        self.selectionChanged.emit((max(t0, 0.0), min(t1, self.duration)))

    def _double_clicked(self, x, y):
        self.referenceRequested.emit(float(x), self.hz(y))

    def _from_guide(self, kind, v, text):
        """Readout suffix: distance of v (s or Hz) from the nearest guide of that kind."""
        near = [g["value"] for g in self.guides if g["kind"] == kind]
        if not near or v <= 0:
            return ""
        n = min(near, key=lambda u: abs(u - v))
        return text.format(float(cents(v / n - 1)) if kind == "f" else v - n, n)

    def _mouse_moved(self, pos):
        for plot in (self.spec, self.dev):
            if plot.isVisible() and plot.vb.sceneBoundingRect().contains(pos):
                p = plot.vb.mapSceneToView(pos)
                text = f"t = {p.x():.3f} s   "
                dt = self._from_guide("t", p.x(), "   ({:+.3f} s from guide {:.3f} s)")
                px = plot.vb.viewPixelSize()[1]  # one pixel, in cents on the deviation plot
                if plot is self.dev:
                    text += f"deviation = {p.y():+.1f} cents{dt}"
                else:
                    f = self.hz(p.y())
                    text += f"f = {f:.1f} Hz"
                    if self._data is not None:
                        times, freqs, db = self._data
                        i = min(np.searchsorted(times, p.x()), len(times) - 1)
                        k = min(np.searchsorted(freqs, f), len(freqs) - 1)
                        text += f"   level = {float(db[i, k]):.1f} dB"
                    text += self._from_guide("f", f, "   ({:+.1f} cents from guide {:.1f} Hz)") + dt
                    px = abs(float(cents(self.hz(p.y() + px) / max(f, 1e-9) - 1)))
                if self.tool == "P":  # how fine the pencil is at this zoom
                    step = f"one point every {self.pencil_step():.3g} s, " if self.quantize else ""
                    text += f"   pencil: {step}1 pixel = {px:.2f} cents"
                return self.cursorInfo.emit(text)
