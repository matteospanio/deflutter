"""Spectrogram and deviation plots (pyqtgraph) with drag-to-select time ranges.

Mouse: left-drag selects a time range (drag the edges to adjust it), middle-drag pans, right-drag or
the wheel zooms (over an axis: that axis only), double-click on the spectrogram adds a reference there.
The axes work like the rulers of an image editor: a left-drag that starts on one pulls a guide line
into the plot. In draw mode a click adds a control point to a hand-drawn reference and the points can
be dragged. The frequency axis can be linear, log or mel.
"""
import numpy as np
import pyqtgraph as pg
from PySide6 import QtCore, QtWidgets

from .analysis import cents, hand_curve

ORANGE = (255, 150, 30)
GUIDE = (0, 220, 255)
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
    """An axis that is also a ruler: a left-drag starting on it pulls a guide into the plot."""
    sigPull = QtCore.Signal(object, bool)  # scene position, drag finished

    def mouseDragEvent(self, ev):
        if ev.button() != QtCore.Qt.MouseButton.LeftButton:
            return super().mouseDragEvent(ev)  # middle: pan this axis, right: zoom it
        ev.accept()
        self.sigPull.emit(ev.scenePos(), ev.isFinish())


class FreqAxis(GuideAxis):
    """Left axis labelled in Hz whatever the scale; log/mel ticks sit on round 1-2-5 frequencies."""

    sigScale = QtCore.Signal(str)  # scale chosen from the right-click menu

    def __init__(self):
        super().__init__("left")
        self.fscale = "log"  # (AxisItem already uses self.scale)

    def mouseClickEvent(self, ev):
        if ev.button() != QtCore.Qt.MouseButton.RightButton:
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
        nice = np.array([m * 10.0 ** e for e in range(1, 6) for m in (1, 2, 5)])
        ys = fwd(nice[(nice >= inv(minVal)) & (nice <= inv(maxVal))])
        ticks, gap = [], (maxVal - minVal) / 12  # skip ticks that would crowd the previous one
        for y in ys:
            if not ticks or y - ticks[-1] >= gap:
                ticks.append(float(y))
        return [(1.0, ticks)]

    def tickStrings(self, values, scale, spacing):
        return [_hz(float(SCALES[self.fscale][1](v))) for v in values]


class SelectViewBox(pg.ViewBox):
    sigSelect = QtCore.Signal(float, float, bool)  # t0, t1, drag finished
    sigDoubleClick = QtCore.Signal(float, float)  # view coordinates
    sigClick = QtCore.Signal(float, float)  # view coordinates, draw mode only
    draw = False

    def mouseDragEvent(self, ev, axis=None):
        if axis is not None or ev.button() != QtCore.Qt.MouseButton.LeftButton:
            return super().mouseDragEvent(ev, axis)
        ev.accept()
        x0 = self.mapSceneToView(ev.buttonDownScenePos()).x()
        x1 = self.mapSceneToView(ev.scenePos()).x()
        self.sigSelect.emit(min(x0, x1), max(x0, x1), ev.isFinish())

    def mouseClickEvent(self, ev):
        if ev.button() == QtCore.Qt.MouseButton.LeftButton and (self.draw or ev.double()):
            ev.accept()
            p = self.mapSceneToView(ev.scenePos())
            if not self.draw:
                self.sigDoubleClick.emit(p.x(), p.y())
            elif not ev.double():  # the first click of a double-click has already added its point
                self.sigClick.emit(p.x(), p.y())
        else:
            super().mouseClickEvent(ev)


class EdgeRegion(pg.LinearRegionItem):
    """Region with draggable edges whose body lets drags through, so a new selection can start inside."""

    def mouseDragEvent(self, ev):
        pass  # not accepted: the ViewBox below receives the drag

    def hoverEvent(self, ev):
        pass


class Handles(pg.ScatterPlotItem):
    """Control points of a hand-drawn line: drag one to move it, right-click it to remove it."""
    sigMoved = QtCore.Signal(int, float, float, bool)  # index, x, y, drag finished
    sigRemoved = QtCore.Signal(int)
    _i = None

    def mouseDragEvent(self, ev):
        if ev.button() != QtCore.Qt.MouseButton.LeftButton:
            return ev.ignore()
        if ev.isStart():
            pts = self.pointsAt(ev.buttonDownPos())
            if not len(pts):
                return ev.ignore()  # not on a point: the ViewBox below starts a selection
            self._i, self._off = pts[0].index(), pts[0].pos() - ev.buttonDownPos()
        elif self._i is None:
            return ev.ignore()
        ev.accept()
        p = ev.pos() + self._off
        i = self._i
        if ev.isFinish():
            self._i = None
        self.sigMoved.emit(i, p.x(), p.y(), ev.isFinish())

    def mouseClickEvent(self, ev):
        pts = self.pointsAt(ev.pos())
        if not len(pts):
            return ev.ignore()
        ev.accept()  # a click on a point never adds another one on top of it
        if ev.button() == QtCore.Qt.MouseButton.RightButton:
            self.sigRemoved.emit(pts[0].index())


def _curve(color, width=1, style=QtCore.Qt.PenStyle.SolidLine):
    return pg.PlotDataItem(pen=pg.mkPen(color, width=width, style=style), connect="finite")


class PlotView(pg.GraphicsLayoutWidget):
    selectionChanged = QtCore.Signal(object)  # (t0, t1) when a drag/edge move finishes
    referenceRequested = QtCore.Signal(float, float)  # time s, frequency Hz
    eventEdited = QtCore.Signal(int, float, float)  # index, start, end
    cursorInfo = QtCore.Signal(str)
    guidesChanged = QtCore.Signal(object)  # dict(f=[Hz], t=[s]) after a guide is added, moved or removed
    guideAsF0 = QtCore.Signal(float)  # "use this frequency guide as a nominal frequency"
    pointAdded = QtCore.Signal(float, float)  # draw mode click: time s, frequency Hz
    pointsEdited = QtCore.Signal(int, object)  # track index, its new [[s, Hz]] control points

    def __init__(self):
        super().__init__()
        self.faxis = FreqAxis()
        axes = [{"left": self.faxis, "bottom": GuideAxis("bottom")}, {"bottom": GuideAxis("bottom")}]
        self.spec = self.addPlot(row=0, col=0, viewBox=SelectViewBox(), axisItems=axes[0])
        self.dev = self.addPlot(row=1, col=0, viewBox=SelectViewBox(), axisItems=axes[1])
        self.ci.layout.setRowStretchFactor(0, 3)
        self.ci.layout.setRowStretchFactor(1, 1)
        self.dev.setXLink(self.spec)
        self.spec.setLabel("left", "Frequency (Hz)")
        self.dev.setLabel("left", "Deviation (cents)")
        self.dev.setLabel("bottom", "Time", units="s")
        for p in (self.spec, self.dev):
            p.hideButtons()
            p.setMenuEnabled(False)
            p.vb.sigSelect.connect(self._dragged)
        self.dev.showGrid(y=True, alpha=0.2)
        self.spec.getAxis("bottom").setStyle(showValues=False)  # the deviation plot below carries the time axis
        self.spec.vb.sigDoubleClick.connect(self._double_clicked)
        self.spec.vb.sigClick.connect(lambda x, y: self.pointAdded.emit(float(x), self.hz(y)))
        self.faxis.sigPull.connect(lambda pos, done: self._pulled("f", pos, done))
        for ax in axes:
            ax["bottom"].sigPull.connect(lambda pos, done: self._pulled("t", pos, done))
        self.guides = []  # dict(kind "f" | "t", value Hz | s, lines: one per plot it shows in)
        self._pull = None  # the guide being dragged out of a ruler
        self.draw = False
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

    # ---- overlays
    def set_curves(self, tracks, t=None, combined=None, thresholds=None, profiles=(), residual=None,
                   show_tracks=True):
        """tracks: [dict(f_obs, f0, color, enabled, e)] on time grid t (e = relative deviation).
        combined / residual: relative deviation curves; thresholds: (on, off); profiles: [(t, e)].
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

        for i, tr in enumerate(tracks):
            style = QtCore.Qt.PenStyle.SolidLine if tr["enabled"] else QtCore.Qt.PenStyle.DotLine
            if show_tracks:
                line = _curve(tr["color"], 2 if tr["enabled"] else 1, style)
                add(self.spec, line, t, self.fy(tr["f_obs"]))
                if self.draw and tr.get("points"):
                    self._add_handles(i, tr, line, t)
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

    def _add_handles(self, i, tr, line, t):
        """Draggable control points of hand-drawn track i; the line follows the drag live, the rest
        of the app hears about it once, on release."""
        pts = np.array(tr["points"], float)
        style = dict(size=11, pen=pg.mkPen("w"), brush=pg.mkBrush(tr["color"]))
        h = Handles(x=pts[:, 0], y=self.fy(pts[:, 1]), **style)
        h.setZValue(30)
        self.spec.addItem(h)
        self._dyn.append((self.spec, h))

        def moved(k, x, y, finished):
            pts[k] = float(np.clip(x, 0, self.duration)), self.hz(self._snap("f", y))
            h.setData(x=pts[:, 0], y=self.fy(pts[:, 1]), **style)
            line.setData(t, self.fy(hand_curve(pts, t)))
            if finished:
                self.pointsEdited.emit(i, sorted(pts.tolist()))

        h.sigMoved.connect(moved)
        h.sigRemoved.connect(lambda k: self.pointsEdited.emit(i, np.delete(pts, k, 0).tolist()))

    def set_draw(self, on):
        """Draw mode: clicks on the spectrogram add points, hand-drawn lines show their handles
        (after the next set_curves)."""
        self.draw = self.spec.vb.draw = on
        self.spec.vb.setCursor(QtCore.Qt.CursorShape.CrossCursor if on else QtCore.Qt.CursorShape.ArrowCursor)

    # ---- guides
    def set_guides(self, guides):
        """guides: dict(f=[Hz], t=[s])."""
        for g in list(self.guides):
            self._remove_guide(g)
        for kind in "ft":
            for v in guides.get(kind, []):
                self._add_guide(kind, v)

    def _add_guide(self, kind, value):
        opts = dict(movable=True, pen=pg.mkPen(GUIDE, style=QtCore.Qt.PenStyle.DashLine),
                    hoverPen=pg.mkPen(GUIDE, width=2))
        label = dict(label="", labelOpts=dict(position=0.96, color=GUIDE, fill=(0, 0, 0, 160)))
        if kind == "f":  # label left-aligned at the left edge, above the line (below it near the top)
            label["labelOpts"].update(position=0.01, anchors=[(0, 0), (0, 1)])
            lines = [pg.InfiniteLine(angle=0, **opts, **label)]
        else:  # a time guide crosses both plots
            lines = [pg.InfiniteLine(angle=90, **opts, **label), pg.InfiniteLine(angle=90, **opts)]
        g = dict(kind=kind, value=float(value), lines=lines)
        for plot, ln in zip((self.spec, self.dev), lines):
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
        for plot, ln in zip((self.spec, self.dev), g["lines"]):
            plot.removeItem(ln)

    def _place(self, g):
        """Put the lines of guide g at its value and refresh its label."""
        v = float(self.fy(g["value"])) if g["kind"] == "f" else g["value"]
        for ln in g["lines"]:
            ln.blockSignals(True)
            ln.setValue(v)
            ln.blockSignals(False)
        g["lines"][0].label.setFormat(f"{g['value']:.1f} Hz" if g["kind"] == "f" else f"{g['value']:.3f} s")

    def _guide_moved(self, g, ln):
        g["value"] = self.hz(ln.value()) if g["kind"] == "f" else float(ln.value())
        self._place(g)

    def _guide_dropped(self, g):
        (x0, x1), (y0, y1) = self.spec.vb.viewRange()
        lo, hi = (y0, y1) if g["kind"] == "f" else (x0, x1)
        if not lo <= g["lines"][0].value() <= hi:  # dragged off the plot: gone, as in an image editor
            self.guides.remove(g)
            QtCore.QTimer.singleShot(0, lambda: [pl.removeItem(ln) for pl, ln in zip((self.spec, self.dev), g["lines"])])
        self._guides_edited()

    def _guides_edited(self):
        self.guidesChanged.emit({k: sorted(g["value"] for g in self.guides if g["kind"] == k) for k in "ft"})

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
        p = self.spec.vb.mapSceneToView(pos)
        value = self.hz(p.y()) if kind == "f" else p.x()
        if self._pull is None:
            self._pull = self._add_guide(kind, value)
        self._pull["value"] = float(value)
        self._place(self._pull)
        if finished:
            area = self.spec.vb.sceneBoundingRect()
            if kind == "t":
                area = area.united(self.dev.vb.sceneBoundingRect())
            if not area.contains(pos):
                self._remove_guide(self._pull)
            self._pull = None
            self._guides_edited()

    def _snap(self, kind, v):
        """v (seconds for "t", spectrogram y for "f") moved onto the nearest guide within SNAP_PX pixels."""
        near = [g["lines"][0].value() for g in self.guides if g["kind"] == kind]
        if near:
            n = min(near, key=lambda u: abs(u - v))
            if abs(n - v) <= SNAP_PX * self.spec.vb.viewPixelSize()[kind == "f"]:
                return n
        return v

    def set_events(self, events):
        """events: [(start, end, enabled)]. Editable (edge-drag) in the deviation plot, shaded on the
        spectrogram."""
        for plot, item in self._event_items:
            plot.removeItem(item)
        self._event_items = []
        for i, (s, e, on) in enumerate(events):
            alpha = 60 if on else 20
            shade = pg.LinearRegionItem((s, e), movable=False, brush=(*ORANGE, alpha // 3), pen=pg.mkPen(None))
            edit = EdgeRegion((s, e), brush=(*ORANGE, alpha), hoverBrush=(*ORANGE, alpha), pen=pg.mkPen(ORANGE))
            edit.sigRegionChangeFinished.connect(
                lambda r, i=i: self.eventEdited.emit(i, *(self._snap("t", v) for v in r.getRegion())))
            for plot, item in ((self.spec, shade), (self.dev, edit)):
                item.setZValue(5)
                plot.addItem(item)
                self._event_items.append((plot, item))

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
            if plot.vb.sceneBoundingRect().contains(pos):
                p = plot.vb.mapSceneToView(pos)
                dt = self._from_guide("t", p.x(), "   ({:+.3f} s from guide {:.3f} s)")
                if plot is self.dev:
                    self.cursorInfo.emit(f"t = {p.x():.3f} s   deviation = {p.y():+.1f} cents{dt}")
                    return
                f = self.hz(p.y())
                text = f"t = {p.x():.3f} s   f = {f:.1f} Hz"
                if self._data is not None:
                    times, freqs, db = self._data
                    i = min(np.searchsorted(times, p.x()), len(times) - 1)
                    k = min(np.searchsorted(freqs, f), len(freqs) - 1)
                    text += f"   level = {float(db[i, k]):.1f} dB"
                self.cursorInfo.emit(text + self._from_guide("f", f, "   ({:+.1f} cents from guide {:.1f} Hz)") + dt)
