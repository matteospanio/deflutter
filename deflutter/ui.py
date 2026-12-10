"""Main window: start page (recent projects) and a single workspace with a short panel.

Workflow: Correct (one button: find the reference tones, choose what to correct, render the preview)
-> listen -> Export. Every step can also be done by hand: references can be drawn or edited point by
point on the spectrogram, with guide lines pulled out of the axes. The settings sit in a collapsed
Advanced box, built from the table in guide.py, which also feeds the tooltips and the quick guide.
Long operations run in a QThreadPool worker (progress + cancel); the GUI thread only applies results.
"""
import copy
import json
import threading
import traceback
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
from PySide6 import QtCore, QtGui, QtWidgets
from scipy.signal import resample_poly

from . import __version__, audio, correction, guide
from . import analysis as A
from .plot import PlotView
from .store import Store, cache_key

try:  # playback is optional: the app still works without a usable QtMultimedia backend
    from PySide6.QtMultimedia import QAudio, QAudioFormat, QAudioSink, QMediaDevices
except ImportError:
    QAudioSink = None

COLORS = ["#4fc3f7", "#aed581", "#f06292", "#ffd54f", "#ba68c8", "#4db6ac", "#ff8a65", "#90a4ae"]
DEFAULTS = dict(
    # analysis
    fmin=20.0, fmax=0.0, n_fft=8192, hop=1024, window="hann", prominence=6.0, search=15.0,
    # display
    freq_scale="mel", dyn_range=90.0,
    # detection
    k_on=4.0, k_off=2.0, min_dur_ms=100.0, gap_ms=300.0, roll_ms=150.0, smooth_ms=0.0, drift_s=0.0, coh_tol=25.0,
    # correction and export
    pv_fft=4096, pv_overlap=8, transient=True, tail_s=1.0, timing=False, bit_depth="24",
)
LIVE = ("k_on", "k_off", "roll_ms", "smooth_ms", "drift_s", "coh_tol")  # settings the plots follow at once
DISPLAY_KEY = "display-v1"
AUDIO_FILTER = "Audio files (*.wav *.flac *.aif *.aiff *.ogg *.opus *.mp3);;All files (*)"


class Cancelled(Exception):
    pass


class _TaskSignals(QtCore.QObject):
    done = QtCore.Signal(object)
    failed = QtCore.Signal(str)
    progress = QtCore.Signal(int)


class _Task(QtCore.QRunnable):
    """Runs fn(progress) off the GUI thread; progress(fraction) raises Cancelled once cancel is set."""

    def __init__(self, fn, cancel):
        super().__init__()
        self.setAutoDelete(False)
        self.fn, self.cancel, self.sig = fn, cancel, _TaskSignals()

    def run(self):
        def progress(f):
            if self.cancel.is_set():
                raise Cancelled()
            self.sig.progress.emit(int(100 * f))

        try:
            result = self.fn(progress)
        except Cancelled:
            self.sig.failed.emit("Cancelled.")
        except Exception as exc:  # reported in the GUI, never lost
            traceback.print_exc()
            self.sig.failed.emit(f"{type(exc).__name__}: {exc}")
        else:
            self.sig.done.emit(result)


class _Stream(QtCore.QIODevice):
    """Pull-mode int16 PCM source for QAudioSink: samples [a, b) of get(a, b) are converted (and
    resampled to the device rate) about 0.25 s at a time, so long files start at once and need no
    full-length copy. Each block is resampled with enough real neighbours on both sides, aligned to the
    polyphase grid, that the blocks join exactly as if the whole range were resampled at once."""

    def __init__(self, get, length, a, b, sr, rate):
        super().__init__()
        self.get, self.length, self.pos, self.end = get, length, a, b
        g = np.gcd(sr, rate)
        self.up, self.down = rate // g, sr // g
        self.block = self.down * max(1, sr // 4 // self.down)  # ~0.25 s, a multiple of down
        self.pad = 64 * self.down if self.up != self.down else 0  # >> the resample_poly filter half-length
        self.buf = b""
        self.open(QtCore.QIODevice.OpenModeFlag.ReadOnly)

    def _convert_next(self):
        a, b = self.pos, min(self.pos + self.block, self.end)
        if a >= b:
            return False
        a0 = a - min(self.pad, a // self.down * self.down)  # a - a0 is a multiple of down
        b0 = min(b + self.pad, self.length)
        seg = self.get(a0, b0)
        if seg.shape[1] > 2:
            seg = seg.mean(axis=1, keepdims=True)
        if self.up != self.down:
            i = (a - a0) * self.up // self.down
            seg = resample_poly(seg, self.up, self.down, axis=0)[i:i + -(-(b - a) * self.up // self.down)]
        self.buf += (np.clip(seg, -1, 1) * 32767).astype("<i2").tobytes()
        self.pos = b
        return True

    def isSequential(self):
        return True

    def readData(self, maxlen):
        while len(self.buf) < maxlen and self._convert_next():
            pass
        out, self.buf = self.buf[:maxlen], self.buf[maxlen:]
        return out

    def writeData(self, data):
        return -1


class Player(QtCore.QObject):
    """Plays samples [t0, t1) of a source get(a, b) -> float [n, channels] through QAudioSink, streamed
    block by block (see _Stream); optional looping."""

    def __init__(self, parent):
        super().__init__(parent)
        self.sink = self.buf = None
        self.args = None

    def play(self, get, length, channels, sr, t0, t1, loop):
        self.stop()
        if QAudioSink is None:
            raise RuntimeError("QtMultimedia is not available: playback disabled")
        dev = QMediaDevices.defaultAudioOutput()
        if dev.isNull():
            raise RuntimeError("no audio output device")
        fmt = QAudioFormat()
        fmt.setSampleRate(sr)
        fmt.setChannelCount(channels if channels <= 2 else 1)  # more than 2: mixed to mono
        fmt.setSampleFormat(QAudioFormat.SampleFormat.Int16)
        rate = sr
        if not dev.isFormatSupported(fmt):  # e.g. 96 kHz on a 48 kHz device
            rate = dev.preferredFormat().sampleRate()
            fmt.setSampleRate(rate)
        self.buf = _Stream(get, length, int(t0 * sr), int(t1 * sr), sr, rate)
        self.sink = QAudioSink(dev, fmt)
        self.sink.stateChanged.connect(self._state)
        self.args = (get, length, channels, sr, t0, t1, loop)
        self.sink.start(self.buf)

    def position(self):
        if self.sink is None:
            return None
        return self.args[4] + self.sink.processedUSecs() / 1e6

    def stop(self):
        if self.sink is not None:
            self.sink.stateChanged.disconnect(self._state)
            self.sink.stop()
        self.sink = self.buf = self.args = None

    def _state(self, state):
        if state == QAudio.State.IdleState:  # buffer drained
            if self.args and self.args[6]:
                self.play(*self.args)
            else:
                self.stop()


class MainWindow(QtWidgets.QMainWindow):
    def __init__(self, data_dir=None):
        super().__init__()
        self.setWindowTitle("deflutter")
        self.resize(1500, 900)
        self.setAcceptDrops(True)
        root = data_dir or QtCore.QStandardPaths.writableLocation(
            QtCore.QStandardPaths.StandardLocation.AppDataLocation)
        self.store = Store(root)
        self.pool = QtCore.QThreadPool.globalInstance()
        self.task = None
        self.player = Player(self)
        self._reset_project()
        text = QtWidgets.QTextBrowser()
        text.setHtml(guide.html())
        self.guide_dock = QtWidgets.QDockWidget("Quick guide", self)
        self.guide_dock.setWidget(text)
        self.guide_dock.setMinimumWidth(380)
        self.addDockWidget(QtCore.Qt.DockWidgetArea.RightDockWidgetArea, self.guide_dock)
        self.guide_dock.hide()
        self.stack = QtWidgets.QStackedWidget()
        self.stack.addWidget(self._build_start())
        self.stack.addWidget(self._build_workspace())
        self.setCentralWidget(self.stack)
        self._build_menus()
        self._build_status()
        self.timer = QtCore.QTimer(self, interval=33, timeout=self._tick)
        self.show_start()

    # ================================================================ state
    def _reset_project(self):
        self.pid = None
        self.x = self.sr = self.src_hash = None
        self.state = dict(params=dict(DEFAULTS), selection=None, analysis=None, tracks=[], events=[],
                          guides=dict(f=[], t=[]))
        self.disp = self.disp_corr = self.ana = None
        self.track_cache = {}  # (center, search, seed_t) -> (f_obs, conf) on the current analysis
        self.es, self.e_comb, self.e_span, self.thr, self.profiles = [], None, None, None, []
        self.y = self.e_after = self.corr_id = None
        self.tmap = None  # with timing corrected: knots (source s, corrected s) of the map between the two
        self.undo_stack, self.redo_stack = [], []

    @property
    def params(self):
        return self.state["params"]

    @property
    def duration(self):
        return len(self.x) / self.sr if self.x is not None else 0.0

    def _span(self):
        sel = self.state["selection"]
        return tuple(sel) if sel else (0.0, self.duration)

    def _ana_params(self):
        p = self.params
        fmax = p["fmax"] if p["fmax"] > 0 else self.sr / 2
        return dict(n_fft=int(p["n_fft"]), hop=int(p["hop"]), window=p["window"], fmin=p["fmin"], fmax=fmax)

    # ================================================================ start page
    def _build_start(self):
        w = QtWidgets.QWidget()
        lay = QtWidgets.QVBoxLayout(w)
        lay.setContentsMargins(60, 40, 60, 40)
        title = QtWidgets.QLabel("<h1>deflutter</h1><p>Reference-tone based correction of frequency drift "
                                 "(wow, flutter, speed anomalies) in audio recordings.</p>"
                                 "<p>Drop an audio file anywhere on this window, or start a new project.</p>")
        lay.addWidget(title)
        row = QtWidgets.QHBoxLayout()
        new = QtWidgets.QPushButton("New project from audio file…")
        new.clicked.connect(lambda: self.new_project())
        row.addWidget(new)
        row.addWidget(self._button("Quick guide", self.guide_dock.show, "How to use deflutter (F1)"))
        row.addStretch()
        lay.addLayout(row)
        lay.addWidget(QtWidgets.QLabel("<b>Recent projects</b> (double-click to open)"))
        self.recent = QtWidgets.QListWidget()
        self.recent.itemDoubleClicked.connect(lambda it: self.open_project(it.data(QtCore.Qt.ItemDataRole.UserRole)))
        lay.addWidget(self.recent, 1)
        btns = QtWidgets.QHBoxLayout()
        for text, fn in (("Open", self._open_selected), ("Remove from list", self._delete_selected)):
            b = QtWidgets.QPushButton(text)
            b.clicked.connect(fn)
            btns.addWidget(b)
        btns.addStretch()
        lay.addLayout(btns)
        return w

    def show_start(self):
        self.player.stop()
        self.recent.clear()
        for row in self.store.recent():
            it = QtWidgets.QListWidgetItem(f"{row['name']}    —    {row['source_path']}    ({row['updated_at']})")
            it.setData(QtCore.Qt.ItemDataRole.UserRole, row["id"])
            self.recent.addItem(it)
        self.stack.setCurrentIndex(0)

    def _open_selected(self):
        it = self.recent.currentItem()
        if it:
            self.open_project(it.data(QtCore.Qt.ItemDataRole.UserRole))

    def _delete_selected(self):
        it = self.recent.currentItem()
        if it and self._ask(f"Remove project '{it.text().split('    ')[0]}'? The audio file is not touched."):
            self.store.delete_project(it.data(QtCore.Qt.ItemDataRole.UserRole))
            self.show_start()

    # ================================================================ workspace
    def _build_workspace(self):
        self.widgets = {}  # param key -> widget
        panel = QtWidgets.QWidget()
        col = QtWidgets.QVBoxLayout(panel)

        go = self._button("Correct", self.correct, "Render the corrected preview (Ctrl+R). Whatever you have "
                          "not done yourself is done for you: finding the reference tones and choosing "
                          "what to correct.")
        font = go.font()
        font.setBold(True)
        font.setPointSize(font.pointSize() + 3)
        go.setFont(font)
        go.setMinimumHeight(44)
        row = QtWidgets.QHBoxLayout()
        row.addWidget(go, 1)
        row.addWidget(self._button("Guide", self.guide_dock.show, "How to use deflutter and what every "
                                   "setting does (F1)"))
        col.addLayout(row)
        self.span_label = QtWidgets.QLabel()
        self.residual_label = QtWidgets.QLabel("No preview rendered.")
        for label in (self.span_label, self.residual_label):
            label.setWordWrap(True)
            col.addWidget(label)

        g, f = self._group(col, "1 · Reference tone")
        self.draw_btn = self._button("Draw by hand  (P)", None, "Click along a tone on the spectrogram to trace "
                                     "it yourself; drag a point to move it, right-click to remove it")
        self.draw_btn.setCheckable(True)
        self.draw_btn.toggled.connect(self._toggle_draw)
        row = QtWidgets.QHBoxLayout()
        row.addWidget(self._button("Find tones", self.analyze, "Search the selection (whole file if none) for "
                                   "steady tones and follow them"))
        row.addWidget(self.draw_btn)
        f.addRow(row)
        self.tracks_table = self._table(["On", "f0 (Hz)", "Search ±%", "Type", "Conf (dB)", "Peak (cents)"])
        self.tracks_table.itemChanged.connect(self._track_edited)
        f.addRow(self.tracks_table)
        row = QtWidgets.QHBoxLayout()
        row.addWidget(self._button("Edit by hand", self._edit_by_hand, "Turn the selected tracked line into "
                                   "points you can drag where the tracking went wrong"))
        row.addWidget(self._button("Re-estimate f0", self._reestimate_f0, "Recompute the nominal frequency "
                                   "of the selected rows"))
        row.addWidget(self._button("Remove", self._remove_tracks, "Remove the selected references"))
        f.addRow(row)

        g, f = self._group(col, "2 · What to correct")
        row = QtWidgets.QHBoxLayout()
        row.addWidget(self._button("Whole selection", self._flatten, "Flatten the speed curve over the whole "
                                   "selection (whole file if none): for tapes that wobble all the time"))
        row.addWidget(self._button("Only anomalies", self.detect, "Correct only the stretches where the speed "
                                   "clearly leaves its normal range; the rest stays untouched"))
        row.addWidget(self._button("Add selection", self._add_event, "Correct the selected time range too"))
        f.addRow(row)
        self.events_table = self._table(["On", "Timing", "Start (s)", "End (s)", "Peak (cents)", "Check", "Intensity"])
        self.events_table.horizontalHeaderItem(1).setToolTip(
            "<p>Ticked: this stretch is replayed at the right speed, so its timing is corrected with its "
            "pitch and the file changes length. Unticked: only its pitch is corrected.</p>")
        self.events_table.itemChanged.connect(self._event_edited)
        self.events_table.cellDoubleClicked.connect(self._event_zoom)
        f.addRow(self.events_table)
        row = QtWidgets.QHBoxLayout()
        row.addWidget(self._button("Enable all", self._enable_events, "Switch every stretch on, whatever its check"))
        row.addWidget(self._button("Delete", self._delete_events, "Delete the selected stretches"))
        f.addRow(row)
        f.addRow(guide.SETTINGS["timing"][0], self._param("timing"))

        g, f = self._group(col, "3 · Listen and export")
        self.play_btn = self._button("Play / Stop  (Space)", self.toggle_play, "Plays the selection, else the view")
        f.addRow(self.play_btn)
        self.source = self._radios(f, "Listen", ["Original", "Corrected", "Difference"], self._source_changed)
        self.view_src = self._radios(f, "Spectrogram", ["Original", "Corrected"],
                                     lambda: (self._show_spectrogram(), self._refresh_plots()))
        self.loop = QtWidgets.QCheckBox("Loop selection  (Ctrl+L)")
        f.addRow(self.loop)
        row = QtWidgets.QHBoxLayout()
        row.addWidget(self._param("bit_depth"))
        row.addWidget(self._button("Export…", self.export, "Write the corrected audio (WAV or FLAC)"), 1)
        f.addRow(guide.SETTINGS["bit_depth"][0], row)

        more = QtWidgets.QToolButton(text="Advanced settings", checkable=True)
        more.setToolButtonStyle(QtCore.Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
        more.setArrowType(QtCore.Qt.ArrowType.RightArrow)
        more.setStyleSheet("border: none")
        col.addWidget(more)
        box = QtWidgets.QWidget()
        inner = QtWidgets.QVBoxLayout(box)
        inner.setContentsMargins(0, 0, 0, 0)
        for title, keys in guide.GROUPS:
            g, f = self._group(inner, title)
            for key in keys:
                f.addRow(guide.SETTINGS[key][0], self._param(key))
                f.labelForField(self.widgets[key]).setToolTip(self.widgets[key].toolTip())
        inner.addWidget(self._button("Reset to automatic", self._reset_params, "Every setting back to the values "
                                     "deflutter chooses for this file"))
        box.hide()
        more.toggled.connect(lambda on: (box.setVisible(on), more.setArrowType(
            QtCore.Qt.ArrowType.DownArrow if on else QtCore.Qt.ArrowType.RightArrow)))
        col.addWidget(box)
        col.addStretch()

        scroll = self.panel = QtWidgets.QScrollArea()
        scroll.setWidget(panel)
        scroll.setWidgetResizable(True)
        scroll.setMinimumWidth(400)
        self.plot = PlotView()
        self.plot.selectionChanged.connect(self._selection_changed)
        self.plot.referenceRequested.connect(self._add_reference)
        self.plot.eventEdited.connect(self._event_dragged)
        self.plot.cursorInfo.connect(lambda s: self.readout.setText(s))
        self.plot.guidesChanged.connect(self._guides_changed)
        self.plot.guideAsF0.connect(self._guide_as_f0)
        self.plot.pointAdded.connect(self._point_added)
        self.plot.pointsEdited.connect(self._points_edited)
        scale = self.widgets["freq_scale"]  # right-click on the frequency ruler, as in RX
        self.plot.faxis.sigScale.connect(lambda name: scale.setCurrentIndex(scale.findData(name)))
        split = QtWidgets.QSplitter()
        split.addWidget(scroll)
        split.addWidget(self.plot)
        split.setStretchFactor(1, 1)
        split.setSizes([420, 1080])
        return split

    def _group(self, layout, title):
        g = QtWidgets.QGroupBox(title)
        f = QtWidgets.QFormLayout(g)
        layout.addWidget(g)
        return g, f

    def _button(self, text, fn, tip=""):
        b = QtWidgets.QPushButton(text)
        b.setToolTip(f"<p>{tip}</p>")  # rich text, so long tips wrap
        if fn:
            b.clicked.connect(lambda: fn())
        return b

    def _table(self, headers):
        t = QtWidgets.QTableWidget(0, len(headers))
        t.setHorizontalHeaderLabels(headers)
        t.verticalHeader().hide()
        t.horizontalHeader().setSectionResizeMode(QtWidgets.QHeaderView.ResizeMode.ResizeToContents)
        t.horizontalHeader().setStretchLastSection(True)
        t.setSelectionBehavior(QtWidgets.QAbstractItemView.SelectionBehavior.SelectRows)
        t.setMinimumHeight(120)
        return t

    def _radios(self, form, label, names, fn):
        box = QtWidgets.QHBoxLayout()
        group = QtWidgets.QButtonGroup(self)
        for i, n in enumerate(names):
            rb = QtWidgets.QRadioButton(n)
            rb.setChecked(i == 0)
            group.addButton(rb, i)
            box.addWidget(rb)
        group.idClicked.connect(lambda _: fn())
        form.addRow(label, box)
        return group

    def _param(self, key):
        """The widget of a setting, built from guide.SETTINGS (which also gives its tooltip)."""
        _, spec, tip = guide.SETTINGS[key]
        if isinstance(spec, bool):
            w = QtWidgets.QCheckBox()
            w.toggled.connect(lambda v: self._set_param(key, v))
        elif isinstance(spec, list):
            w = QtWidgets.QComboBox()
            for v in spec:
                w.addItem(str(v), v)
            w.currentIndexChanged.connect(lambda i: self._set_param(key, w.itemData(i)))
        else:
            lo, hi, step, decimals, suffix, *special = spec
            w = QtWidgets.QDoubleSpinBox()
            w.setRange(lo, hi)
            w.setSingleStep(step)
            w.setDecimals(decimals)
            w.setSuffix(suffix)
            if special:
                w.setSpecialValueText(special[0])
            w.setKeyboardTracking(False)
            w.valueChanged.connect(lambda v: self._set_param(key, v))
        w.setToolTip(f"<p>{tip}</p>")
        self.widgets[key] = w
        return w

    def _params_to_widgets(self):
        for key, w in self.widgets.items():
            w.blockSignals(True)
            v = self.params[key]
            if isinstance(w, QtWidgets.QDoubleSpinBox):
                w.setValue(v)
            elif isinstance(w, QtWidgets.QComboBox):
                w.setCurrentIndex(max(w.findData(v), 0))
            else:
                w.setChecked(v)
            w.blockSignals(False)

    def _set_param(self, key, value):
        self.params[key] = value
        if key in ("freq_scale", "dyn_range") and self.x is not None:
            self._show_spectrogram()
            self._refresh_plots()
            if key == "freq_scale":  # the y coordinate system changed
                self.plot.set_freq_range(20.0, self.sr / 2)
        elif key == "timing":  # the checkbox sets every stretch, the Timing column of the table sets one
            if self.state["events"]:
                self._push_undo()
                for ev in self.state["events"]:
                    ev["timing"] = bool(value)
                return self._update()
        elif key in LIVE and self.ana is not None:
            return self._update()  # thresholds and correction curves follow the setting at once
        elif key in ("fmin", "fmax", "n_fft", "hop", "window") and self.ana is not None:
            self._span_info()
        self._save()

    # ================================================================ menus / status
    def _build_menus(self):
        def act(menu, text, fn, *keys):
            a = QtGui.QAction(text, self)
            a.setShortcuts([QtGui.QKeySequence(k) for k in keys])
            a.triggered.connect(lambda: fn())
            menu.addAction(a)
            return a

        # shortcuts follow iZotope RX wherever it has the same command (its users are ours)
        m = self.menuBar().addMenu("&File")
        act(m, "Open audio file…", self.new_project, "Ctrl+O", "Ctrl+N")
        act(m, "Recent projects", self.show_start, "Ctrl+Shift+O")
        act(m, "Export…", self.export, "Ctrl+E")
        m.addSeparator()
        act(m, "Quit", self.close, "Ctrl+Q")
        m = self.menuBar().addMenu("&Edit")
        act(m, "Correct", self.correct, "Ctrl+R")
        act(m, "Time selection tool", lambda: self.draw_btn.setChecked(False), "T")
        act(m, "Draw reference by hand", self.draw_btn.toggle, "P")
        m.addSeparator()
        act(m, "Undo", self.undo, "Ctrl+Z")
        act(m, "Redo", self.redo, "Ctrl+Y", "Ctrl+Shift+Z")
        act(m, "Select all", lambda: self._selection_changed((0.0, self.duration)), "Ctrl+A")
        act(m, "Deselect / stop drawing", lambda: self.draw_btn.setChecked(False)
            if self.draw_btn.isChecked() else self._selection_changed(None), "Ctrl+D", "Esc")
        m = self.menuBar().addMenu("&View")
        zoom = lambda sx, sy: self.plot.spec.vb.scaleBy((sx, sy))  # noqa: E731
        act(m, "Zoom in", lambda: zoom(0.5, 1), "Ctrl+=")
        act(m, "Zoom out", lambda: zoom(2, 1), "Ctrl+-")
        act(m, "Zoom in on frequency", lambda: zoom(1, 0.5), "Ctrl+Shift+Up")
        act(m, "Zoom out on frequency", lambda: zoom(1, 2), "Ctrl+Shift+Down")
        act(m, "Zoom to selection", lambda: self.plot.zoom_to(*self._span()), "Ctrl+\\")
        act(m, "Zoom out full", self._zoom_all, "Ctrl+0")
        act(m, "Remove all guides", lambda: (self.plot.set_guides({}), self._guides_changed(dict(f=[], t=[]))))
        m = self.menuBar().addMenu("&Playback")
        act(m, "Play / Stop", self.toggle_play, "Space")
        act(m, "Toggle original / corrected", self._toggle_ab, "Shift+B")
        act(m, "Toggle loop", self.loop.toggle, "Ctrl+L")
        a = self.guide_dock.toggleViewAction()
        a.setShortcut(QtGui.QKeySequence("F1"))
        self.menuBar().addMenu("&Help").addAction(a)

    def _build_status(self):
        sb = self.statusBar()
        self.readout = QtWidgets.QLabel()
        sb.addWidget(self.readout, 1)
        self.progress = QtWidgets.QProgressBar(maximumWidth=200)
        self.cancel_btn = QtWidgets.QPushButton("Cancel")
        self.cancel_btn.clicked.connect(lambda: self.task and self.task.cancel.set())
        for w in (self.progress, self.cancel_btn):
            sb.addPermanentWidget(w)
            w.hide()

    def _msg(self, text, ms=8000):
        self.statusBar().showMessage(text, ms)

    def _ask(self, text):
        return QtWidgets.QMessageBox.question(self, "deflutter", text) == QtWidgets.QMessageBox.StandardButton.Yes

    def _warn(self, text):
        QtWidgets.QMessageBox.warning(self, "deflutter", text)

    # ================================================================ tasks
    def run_task(self, label, fn, on_done):
        """Run fn(progress) in the thread pool, one task at a time; on_done(result) runs in the GUI thread."""
        if self.task is not None:
            self._msg("Another operation is still running.")
            return
        self.task = _Task(fn, threading.Event())
        self.task.sig.progress.connect(self.progress.setValue)
        self.task.sig.done.connect(lambda res: self._task_finished(on_done, res))
        self.task.sig.failed.connect(lambda err: self._task_finished(None, err))
        self.progress.setValue(0)
        self.progress.setFormat(f"{label} %p%")
        self.progress.show()
        self.cancel_btn.show()
        self._msg(f"{label}…", 0)
        self.pool.start(self.task)

    def _task_finished(self, on_done, result):
        self.task = None
        self.progress.hide()
        self.cancel_btn.hide()
        self.statusBar().clearMessage()
        if on_done is None:
            self._msg(result)
            if result != "Cancelled.":
                self._warn(result)
            return
        try:
            on_done(result)
        except Exception as exc:
            traceback.print_exc()
            self._warn(f"{type(exc).__name__}: {exc}")

    def wait_idle(self, timeout_ms=600000):
        """Block until the running task has delivered its result (used by scripted/offscreen runs)."""
        timer = QtCore.QElapsedTimer()
        timer.start()
        while self.task is not None and timer.elapsed() < timeout_ms:
            QtCore.QCoreApplication.processEvents(QtCore.QEventLoop.ProcessEventsFlag.AllEvents, 50)

    # ================================================================ projects
    def new_project(self, path=None):
        if path is None:
            path, _ = QtWidgets.QFileDialog.getOpenFileName(self, "Open audio file", "", AUDIO_FILTER)
            if not path:
                return
        self._open(Path(path), None, None)

    def open_project(self, pid):
        row = self.store.project(pid)
        path = Path(row["source_path"])
        if not path.exists():
            new, _ = QtWidgets.QFileDialog.getOpenFileName(self, f"Locate {path.name}", "", AUDIO_FILTER)
            if not new:
                return
            path = Path(new)
            self.store.relocate(pid, path)
        self._open(path, row, json.loads(row["state_json"]))

    def _open(self, path, row, state):
        """Load audio, its display spectrogram and (for saved projects) the cached analysis."""
        self.player.stop()
        store = self.store

        def job(progress):
            x, sr = audio.load(path)
            h = audio.file_hash(path)
            key = cache_key(h, DISPLAY_KEY)
            arr = store.load_arrays(key)
            if arr is None:
                t, f, db = A.display_spectrogram(x, sr, progress=lambda v: progress(0.6 * v))
                store.save_arrays(key, t=t, f=f, db=db)
                arr = dict(t=t, f=f, db=db)
            ana = None
            if state and state.get("analysis"):
                p = dict(DEFAULTS, **state["params"])
                fmax = p["fmax"] if p["fmax"] > 0 else sr / 2
                ana = self._stft_cached(h, x, sr, state["analysis"], dict(
                    n_fft=int(p["n_fft"]), hop=int(p["hop"]), window=p["window"], fmin=p["fmin"], fmax=fmax),
                    lambda v: progress(0.6 + 0.4 * v))
            return x, sr, h, (arr["t"], arr["f"], arr["db"]), ana

        def done(res):
            x, sr, h, disp, ana = res
            if row is not None and h != row["source_hash"]:
                self._warn("The audio file has changed since this project was created; cached analyses "
                           "are recomputed.")
            self._reset_project()
            self.x, self.sr, self.src_hash, self.disp = x, sr, h, disp
            if row is None:
                self.params.update(A.auto_params(sr))
                self.pid = self.store.create_project(path.stem, path, h, sr, x.shape[1], len(x), self.state)
            else:
                self.pid = row["id"]
                self.state.update(state)
                self.state["params"] = dict(DEFAULTS, **state.get("params", {}))
                if ana is not None:
                    self.ana = ana
            self.setWindowTitle(f"deflutter — {path.name}  ({sr} Hz, {x.shape[1]} ch, {self.duration:.1f} s)")
            self._params_to_widgets()
            self.stack.setCurrentIndex(1)
            self.plot.duration = self.duration
            self._show_spectrogram()
            self.plot.reset_view(self.duration, 20.0, sr / 2)
            self.plot.set_selection(self.state["selection"])
            self.plot.set_guides(self.state["guides"])
            self.draw_btn.setChecked(False)
            self._update(save=False)
            if row is not None and self.store.active_correction(self.pid) and self.state["events"]:
                self.render()  # restores the last preview (cache hit: no phase vocoder run)

        self.run_task(f"Loading {path.name}", job, done)

    def _stft_cached(self, h, x, sr, span, p, progress=None):
        key = cache_key(h, round(span[0], 4), round(span[1], 4), p)
        arr = self.store.load_arrays(key)
        if arr is None:
            t, f, db = A.stft_db(x, sr, t0=span[0], t1=span[1], progress=progress, **p)
            self.store.save_arrays(key, t=t, f=f, db=db)
            return t, f, db
        return arr["t"], arr["f"], arr["db"]

    def _save(self):
        if self.pid is not None:
            self.store.save_state(self.pid, self.state)

    def dragEnterEvent(self, ev):
        if ev.mimeData().hasUrls():
            ev.acceptProposedAction()

    def dropEvent(self, ev):
        urls = [u.toLocalFile() for u in ev.mimeData().urls() if u.isLocalFile()]
        if urls:
            self.new_project(urls[0])

    # ================================================================ selection
    def _selection_changed(self, span):
        if self.x is None:
            return
        if span is not None and span[1] - span[0] < 0.5:
            span = None  # a click or a tiny drag clears the selection
            self._msg("Selection cleared (minimum length 0.5 s).")
        self.state["selection"] = list(span) if span else None
        self.plot.set_selection(span)
        self._span_info()
        self._save()

    def _span_info(self):
        t0, t1 = self._span()
        text = ("Working on the whole file" if self.state["selection"] is None
                else f"Working on the selection {t0:.2f} – {t1:.2f} s")
        a = self.state["analysis"]
        if a is not None and (abs(a[0] - t0) > 1e-3 or abs(a[1] - t1) > 1e-3):
            text += f"<br><b>The tones were found on {a[0]:.2f} – {a[1]:.2f} s: press Find tones to update.</b>"
        self.span_label.setText(text)

    def _zoom_all(self):
        if self.x is not None:
            self.plot.reset_view(self.duration, 20.0, self.sr / 2)

    # ================================================================ step 1: reference tones
    def analyze(self, then=None):
        """Find and follow the tones of the selection; then() runs once the result is in."""
        if self.x is None:
            return
        span, p = self._span(), self._ana_params()
        prominence, search = self.params["prominence"], self.params["search"]
        x, sr, h = self.x, self.sr, self.src_hash

        def job(progress):
            ana = self._stft_cached(h, x, sr, span, p, lambda v: progress(0.7 * v))
            progress(0.75)
            return ana, A.propose_references(ana[1], ana[2], prominence, search), span

        self.run_task("Analyzing", job, lambda res: self._analyzed(res, then))

    def _analyzed(self, res, then=None):
        ana, props, span = res
        self._push_undo()
        self.ana, self.track_cache = ana, {}
        self.state["analysis"] = list(span)
        tracks = [tr for tr in self.state["tracks"] if tr["user"]]  # keep what the user added or edited
        for p in props:
            if any(abs(p["f0"] / tr["f0"] - 1) < 5e-3 for tr in tracks):
                continue
            self.track_cache[(p["center"], self.params["search"], None)] = (p["f_obs"], p["conf"])
            tracks.append(dict(center=p["center"], f0=p["f0"], search=self.params["search"], kind=p["kind"],
                               enabled=p["kind"] == "moving", user=False, color=""))
        for i, tr in enumerate(tracks):
            tr["color"] = COLORS[i % len(COLORS)]
        self.state["tracks"], self.state["events"] = tracks, []
        self._clear_render()
        self._update()
        kinds = [tr["kind"] for tr in tracks]
        msg = f"{len(tracks)} references: {kinds.count('moving')} moving, {kinds.count('fixed')} fixed."
        t = ana[0]
        hop = int(round((t[1] - t[0]) * self.sr)) if len(t) > 1 else int(self.params["hop"])
        if hop > self.params["hop"]:  # stft_db bounds memory on long selections
            msg += f" Hop raised to {hop} for this length: narrow the band for finer time resolution."
        self._msg(msg, 15000)
        if not {"moving", "by hand"} & set(kinds):  # (a dialog only when the user asked just for this)
            (self._msg if then else self._warn)(
                "No moving reference tone found. Draw it by hand (P), or double-click it on the spectrogram "
                "and type its nominal f0 in the table. If the selection lies inside an anomaly, include "
                "some steady audio around it.")
        if then:
            then()

    # ================================================================ derived data and refresh
    def _update(self, save=True):
        """Recompute everything derived from state + cached analysis (cheap: no STFT), then refresh."""
        self.es, self.e_comb, self.e_span, self.thr, self.profiles = [], None, None, None, []
        if self.ana is not None:
            t = self.ana[0]
            for tr in self.state["tracks"]:
                f_obs = self._track(tr)[0]
                tr["kind"] = "by hand" if tr.get("points") else A.classify(f_obs, tr["f0"])
                self.es.append(f_obs / tr["f0"] - 1)
            on = [e for e, tr in zip(self.es, self.state["tracks"]) if tr["enabled"]]
            data = np.flatnonzero(np.isfinite(on).any(axis=0)) if on else []
            if len(data) > 1:
                p = self.params
                # where the references say something: a line drawn by hand may cover only a part
                self.e_span = (float(t[data[0]]) if data[0] else -np.inf,
                               float(t[data[-1]]) if data[-1] < len(t) - 1 else np.inf)
                self.e_comb = A.combine(on)
                self.thr = A.thresholds(self.e_comb, p["k_on"], p["k_off"])
                self._derive_events()
        self._refresh_tables()
        self._refresh_plots()
        self._span_info()
        if save:
            if self.y is not None:
                self.residual_label.setText("Edited since the last preview: press <b>Correct</b> to update it.")
            self._save()

    def _smooth(self):
        """Profile smoothing in seconds; auto = only what the analysis window cannot resolve (~ sr / n_fft)."""
        return self.params["smooth_ms"] / 1000 or self.params["n_fft"] / (2 * np.pi * self.sr)

    def _derive_events(self):
        t = self.ana[0]
        p = self.params
        tracks = self.state["tracks"]
        labels = [f"{tr['f0']:.0f} Hz" for tr in tracks if tr["enabled"]]
        es = [e for e, tr in zip(self.es, tracks) if tr["enabled"]]
        fixed = [f"{tr['f0']:.0f}" for tr in tracks if tr["kind"] == "fixed"]
        a0, a1 = self.state["analysis"]
        smooth = self._smooth()
        for ev in self.state["events"]:
            status, msg = A.coherence(t, es, labels, self.e_comb, ev["start"], ev["end"], self.thr[1],
                                      tol=p["coh_tol"] / 100)
            if fixed:
                msg += f". Fixed tones not following the deviation: {', '.join(fixed)} Hz"
            ev["status"], ev["msg"] = status, msg
            open_ends = (ev["start"] <= t[0] + 1e-6 and a0 <= 0, ev["end"] >= t[-1] - 1e-6 and a1 >= self.duration)
            tt, ee = A.fit_profile(t, self.e_comb, ev["start"], ev["end"], p["roll_ms"] / 1000, smooth, open_ends,
                                   (0.0, self.duration), p["drift_s"])
            self.profiles.append((tt, ee * ev["gain"]))

    def _refresh_plots(self):
        if self.x is None:
            return
        tracks = [dict(f_obs=self._track(tr)[0], f0=tr["f0"], color=tr["color"], enabled=tr["enabled"], e=e,
                       points=tr.get("points")) for tr, e in zip(self.state["tracks"], self.es)]  # es: [] w/o analysis
        on = [p for p, ev in zip(self.profiles, self.state["events"]) if ev["enabled"]]
        t = self.ana[0] if self.ana is not None else None
        corrected_view = self.view_src.checkedId() == 1 and self.disp_corr is not None
        self.plot.set_curves(tracks, t, self.e_comb, self.thr, on, self.e_after, show_tracks=not corrected_view)
        self.plot.set_events([(ev["start"], ev["end"], ev["enabled"]) for ev in self.state["events"]])

    def _show_spectrogram(self):
        if self.disp is None:
            return
        corrected = self.view_src.checkedId() == 1 and self.disp_corr is not None
        t, f, db = self.disp_corr if corrected else self.disp
        self.plot.set_spectrogram(t, f, db, self.params["freq_scale"], self.params["dyn_range"])

    def _refresh_tables(self):
        tb = self.tracks_table
        tb.blockSignals(True)
        tb.setRowCount(len(self.state["tracks"]))
        for i, (tr, e) in enumerate(zip(self.state["tracks"], self.es or [None] * len(self.state["tracks"]))):
            conf = self._track(tr)[1] if self.ana is not None else None
            peak = np.nanmax(np.abs(A.cents(e))) if e is not None and np.isfinite(e).any() else float("nan")
            cells = ["", f"{tr['f0']:.2f}", f"{tr['search']:.1f}", tr["kind"],
                     f"{np.median(conf):.1f}" if conf is not None else "", f"{peak:.1f}"]
            for c, text in enumerate(cells):
                it = QtWidgets.QTableWidgetItem(text)
                flags = QtCore.Qt.ItemFlag.ItemIsSelectable | QtCore.Qt.ItemFlag.ItemIsEnabled
                if c in (1, 2):
                    flags |= QtCore.Qt.ItemFlag.ItemIsEditable
                if c == 0:
                    flags |= QtCore.Qt.ItemFlag.ItemIsUserCheckable
                    it.setCheckState(QtCore.Qt.CheckState.Checked if tr["enabled"] else QtCore.Qt.CheckState.Unchecked)
                    it.setBackground(QtGui.QColor(tr["color"]))
                it.setFlags(flags)
                tb.setItem(i, c, it)
        tb.blockSignals(False)

        tb = self.events_table
        tb.blockSignals(True)
        tb.setRowCount(len(self.state["events"]))
        colors = dict(coherent="#2e7d32", unverified="#9e7a00", incoherent="#b71c1c")
        for i, (ev, (tt, ee)) in enumerate(zip(self.state["events"], self.profiles or [((), ())] * len(self.state["events"]))):
            peak = A.cents(ee[np.argmax(np.abs(ee))]) if len(ee) else 0.0
            cells = ["", "", f"{ev['start']:.3f}", f"{ev['end']:.3f}", f"{peak:+.1f}", ev.get("status", ""),
                     f"{ev['gain']:.2f}"]
            for c, text in enumerate(cells):
                it = QtWidgets.QTableWidgetItem(text)
                flags = QtCore.Qt.ItemFlag.ItemIsSelectable | QtCore.Qt.ItemFlag.ItemIsEnabled
                if c in (2, 3, 6):
                    flags |= QtCore.Qt.ItemFlag.ItemIsEditable
                if c in (0, 1):
                    flags |= QtCore.Qt.ItemFlag.ItemIsUserCheckable
                    on = ev["enabled"] if c == 0 else ev.get("timing")
                    it.setCheckState(QtCore.Qt.CheckState.Checked if on else QtCore.Qt.CheckState.Unchecked)
                if c == 5:
                    it.setToolTip(ev.get("msg", ""))
                    it.setForeground(QtGui.QColor("white"))
                    it.setBackground(QtGui.QColor(colors.get(ev.get("status"), "#555")))
                it.setFlags(flags)
                tb.setItem(i, c, it)
        tb.blockSignals(False)

    # ---- references
    def _track(self, tr):
        """(f_obs, conf) of a reference on the current analysis, cached; a hand-drawn one has no conf."""
        if tr.get("points"):
            return A.hand_curve(tr["points"], self.ana[0]), None
        key = (tr["center"], tr["search"], tr.get("seed_t"))
        if key not in self.track_cache:
            t, f, db = self.ana
            seed = None if key[2] is None else int(np.clip(np.searchsorted(t, key[2]), 0, len(t) - 1))
            self.track_cache[key] = A.track(f, db, tr["center"], tr["search"], seed=seed)
        return self.track_cache[key]

    def _add_reference(self, t_click, f):
        """Double-click: follow the tone under the cursor, starting from the clicked frame."""
        if self.ana is None:
            self._msg("Press Find tones first, then double-click a tone to follow it.")
            return
        freqs = self.ana[1]
        if not freqs[0] < f < freqs[-1]:
            self._msg(f"{f:.0f} Hz is outside the analysis band: widen it and press Find tones again.")
            return
        n = len(self.state["tracks"])
        tr = dict(center=f, f0=0.0, search=self.params["search"], seed_t=t_click, kind="", enabled=True,
                  user=True, color=COLORS[n % len(COLORS)])
        tr["f0"] = A.estimate_f0(self._track(tr)[0])
        if not np.isfinite(tr["f0"]):
            self._msg(f"No tone found near {f:.0f} Hz.")
            return
        self._push_undo()
        self.state["tracks"].append(tr)
        self._update()

    def _track_edited(self, item):
        tr = self.state["tracks"][item.row()]
        c = item.column()
        try:
            if c == 0:
                new = dict(enabled=item.checkState() == QtCore.Qt.CheckState.Checked)
            elif c == 1:
                new = dict(f0=float(item.text()), user=True, f0_user=True)
            elif c == 2:
                new = dict(search=min(max(float(item.text()), 0.1), 50.0), user=True)
            else:
                return
        except ValueError:
            self._update(save=False)
            return
        self._push_undo()
        tr.update(new)
        self._update()

    def _selected_rows(self, table):
        return sorted({i.row() for i in table.selectedIndexes()})

    def _reestimate_f0(self):
        rows = self._selected_rows(self.tracks_table) or range(len(self.state["tracks"]))
        self._push_undo()
        for i in rows:
            tr = self.state["tracks"][i]
            tr.update(f0=A.estimate_f0(self._track(tr)[0]), f0_user=False)
        self._update()

    def _remove_tracks(self):
        rows = self._selected_rows(self.tracks_table)
        if rows:
            self._push_undo()
            self.state["tracks"] = [tr for i, tr in enumerate(self.state["tracks"]) if i not in rows]
            self._update()

    # ---- by hand: draw mode and guides
    def _toggle_draw(self, on):
        if on and self.ana is None:  # a hand-drawn line lives on the analysis time grid
            self.draw_btn.setChecked(False)
            if self.x is not None:
                self.analyze(then=lambda: self.draw_btn.setChecked(True))
            return
        self.plot.set_draw(on)
        self._refresh_plots()
        if on:
            self._msg("Click along the tone to add points; drag a point to move it, right-click it to remove "
                      "it. Press T or Esc when done.", 0)
        else:
            self.statusBar().clearMessage()

    def _point_added(self, t, f):
        """Draw-mode click: extend the hand-drawn line within reach (its Search range), else start one."""
        tracks = self.state["tracks"]
        near = [tr for tr in tracks if tr.get("points") and abs(f / tr["f0"] - 1) < tr["search"] / 100]
        self._push_undo()
        if near:
            tr = min(near, key=lambda tr: abs(f / tr["f0"] - 1))
            tr["points"] = sorted(tr["points"] + [[t, f]])
        else:
            tr = dict(center=f, f0=f, search=self.params["search"], kind="", enabled=True, user=True,
                      drawn=True, color=COLORS[len(tracks) % len(COLORS)], points=[[t, f]])
            tracks.append(tr)
        self._hand_changed(tr)

    def _points_edited(self, i, points):
        """A point of hand-drawn reference i was moved or removed on the plot."""
        self._push_undo()
        if points:
            self.state["tracks"][i]["points"] = points
            self._hand_changed(self.state["tracks"][i])
        else:
            del self.state["tracks"][i]
            self._update()

    def _hand_changed(self, tr):
        if not tr.get("f0_user"):  # until the user says where the tone should be, f0 follows the line
            f0 = A.estimate_f0(A.hand_curve(tr["points"], self.ana[0]))
            tr["f0"] = f0 if np.isfinite(f0) else tr["points"][0][1]
        self._update()

    def _edit_by_hand(self):
        """Turn the selected tracked references into points that can be dragged in draw mode."""
        tracks = self.state["tracks"]
        rows = [i for i in self._selected_rows(self.tracks_table) if not tracks[i].get("points")]
        if self.ana is None or not rows:
            self._msg("Select a tracked reference in the table first.")
            return
        self._push_undo()
        for i in rows:
            tracks[i].update(points=A.hand_points(self.ana[0], self._track(tracks[i])[0], self._smooth()),
                             user=True)
        self._update()
        self.draw_btn.setChecked(True)

    def _guides_changed(self, guides):
        self.state["guides"] = guides
        self._save()

    def _guide_as_f0(self, f):
        tracks = self.state["tracks"]
        if not tracks:
            self._msg("There is no reference yet to give this frequency to.")
            return
        self._push_undo()
        tr = min(tracks, key=lambda tr: abs(np.log(f / tr["f0"])))
        self._msg(f"Nominal frequency of the {tr['f0']:.1f} Hz reference set to {f:.2f} Hz.")
        tr.update(f0=f, user=True, f0_user=True)
        self._update()

    def _reset_params(self):
        self.state["params"] = dict(DEFAULTS, **(A.auto_params(self.sr) if self.sr else {}))
        self._params_to_widgets()
        if self.x is not None:
            self._show_spectrogram()
            self.plot.set_freq_range(20.0, self.sr / 2)
            self._update()

    # ================================================================ step 2: what to correct
    def correct(self):
        """The one-button path: whatever is still missing is done automatically, then the preview is
        rendered. Nothing the user did by hand is replaced."""
        if self.x is None:
            return
        if self.ana is None:
            return self.analyze(then=self.correct)
        if self.e_comb is None:
            return self._warn("There is no reference tone to follow. Tick one in the table, double-click a "
                              "tone on the spectrogram to follow it, or draw it by hand (P).")
        if not self.state["events"]:
            # the anomalies alone if the speed is steady between them (under one cent RMS left), else all
            m, spans = self._detect_spans()
            t, e = self.ana[0][m], self.e_comb[m]
            if A.leftover(t, e, spans) > A.CENT:
                self._flatten()
            elif spans:
                self.detect()
            else:
                return self._msg(f"Nothing to correct: the speed error is only "
                                 f"{A.cents(A.leftover(t, e, [])):.2f} cents RMS.", 15000)
        self.render()

    def _event(self, start, end, user=True):
        """A stretch to correct. timing: also replay it at the right speed (varispeed), not only repitch it."""
        return dict(start=start, end=end, enabled=True, gain=1.0, user=user, timing=bool(self.params["timing"]))

    def _detect_spans(self):
        """(mask of the frames the enabled references cover, anomalies detected inside it)."""
        p, t = self.params, self.ana[0]
        m = (t >= self.e_span[0]) & (t <= self.e_span[1])
        return m, A.detect_events(t[m], self.e_comb[m], *self.thr, p["min_dur_ms"] / 1000, p["gap_ms"] / 1000,
                                  p["roll_ms"] / 1000)

    def detect(self):
        if self.e_comb is None:
            self._msg("Find the tones first and enable at least one reference.")
            return
        t = self.ana[0]
        spans = self._detect_spans()[1]
        self._push_undo()
        self.state["events"] = [self._event(s, e, user=False) for s, e in spans]
        self._update(save=False)
        # global correction only where the references agree; a single reference is trusted only if no
        # fixed tone contradicts it (doc: never apply a global correction to an inconsistent deviation)
        fixed = any(tr["kind"] == "fixed" for tr in self.state["tracks"])
        for ev in self.state["events"]:
            ev["enabled"] = ev["status"] == "coherent" or (ev["status"] == "unverified" and not fixed)
        self._clear_render()
        self._update()
        off = sum(not ev["enabled"] for ev in self.state["events"])
        msg = f"{len(spans)} anomalies detected" + (f", {off} left disabled (see Check column)." if off else ".")
        if A.leftover(t, self.e_comb, spans) > A.CENT:
            msg += " The speed also wobbles between them: use Whole selection."
        self._msg(msg, 15000)

    def _flatten(self):
        """One event over the selection (whole analysed range if none): the deviation is corrected
        everywhere, with no thresholds. Events it overlaps are replaced, or ratio_curve would add them up."""
        if self.e_comb is None:
            self._msg("Find the tones first and enable at least one reference.")
            return
        (t0, t1), (a0, a1), (d0, d1) = self._span(), self.state["analysis"], self.e_span
        t0, t1 = max(t0, a0, d0), min(t1, a1, d1)
        if t1 <= t0:
            self._msg("The selection lies outside the enabled references.")
            return
        self._push_undo()
        keep = [ev for ev in self.state["events"] if ev["end"] < t0 or ev["start"] > t1]
        self.state["events"] = sorted(keep + [self._event(t0, t1)], key=lambda ev: ev["start"])
        self._clear_render()
        self._update()
        self._msg(f"Correcting everything between {t0:.2f} and {t1:.2f} s. Press Correct to hear it.")

    def _add_event(self):
        if self.e_comb is None or self.state["selection"] is None:
            self._msg("Find the tones and select a time range first.")
            return
        t0, t1 = self._span()
        self._push_undo()
        self.state["events"].append(self._event(t0, t1))
        self.state["events"].sort(key=lambda ev: ev["start"])
        self._update()

    def _event_edited(self, item):
        ev = self.state["events"][item.row()]
        c = item.column()
        try:
            if c in (0, 1):
                new = {("enabled", "timing")[c]: item.checkState() == QtCore.Qt.CheckState.Checked}
            elif c in (2, 3):
                new = {("start", "end")[c - 2]: float(item.text()), "user": True}
            elif c == 6:
                new = dict(gain=min(max(float(item.text()), 0.0), 2.0), user=True)
            else:
                return
        except ValueError:
            self._update(save=False)
            return
        self._push_undo()
        ev.update(new)
        if ev["end"] <= ev["start"]:
            ev["start"], ev["end"] = ev["end"], ev["start"]
        self._update()

    def _event_dragged(self, i, start, end):
        self._push_undo()
        self.state["events"][i].update(start=start, end=end, user=True)
        self._update()

    def _event_zoom(self, row, col):
        if col in (4, 5):
            ev = self.state["events"][row]
            self.plot.zoom_to(ev["start"], ev["end"])

    def _enable_events(self):
        self._push_undo()
        for ev in self.state["events"]:
            ev["enabled"] = True
        self._update()

    def _delete_events(self):
        rows = self._selected_rows(self.events_table)
        if rows:
            self._push_undo()
            self.state["events"] = [ev for i, ev in enumerate(self.state["events"]) if i not in rows]
            self._update()

    # ================================================================ undo
    def _push_undo(self):
        self.undo_stack = self.undo_stack[-99:] + [copy.deepcopy((self.state["tracks"], self.state["events"]))]
        self.redo_stack.clear()

    def _restore(self, src, dst):
        if src:
            dst.append(copy.deepcopy((self.state["tracks"], self.state["events"])))
            self.state["tracks"], self.state["events"] = src.pop()
            self._update()

    def undo(self):
        self._restore(self.undo_stack, self.redo_stack)

    def redo(self):
        self._restore(self.redo_stack, self.undo_stack)

    # ================================================================ render
    def _clear_render(self):
        self.y = self.disp_corr = self.e_after = self.corr_id = self.tmap = None
        self.residual_label.setText("No preview rendered.")
        if self.view_src.checkedId() == 1:
            self._show_spectrogram()

    def render(self):
        on = [(p, ev) for p, ev in zip(self.profiles, self.state["events"]) if ev["enabled"]]
        if not on:
            self._msg("Nothing is switched on in the What to correct table.")
            return
        p = self.params
        t = self.ana[0]
        # two passes: the stretches whose pitch alone is corrected (phase vocoder, same length), then
        # those whose timing is corrected too (varispeed, on the result of the first)
        pitch = [pr for pr, ev in on if not ev.get("timing")]
        timed = [pr for pr, ev in on if ev.get("timing")]
        spans = [(float(tt[0]), float(tt[-1])) for tt, _ in pitch]
        every = [(float(tt[0]), float(tt[-1])) for tt, _ in pitch + timed]
        r = A.ratio_curve(t, pitch)
        pv = dict(n_fft=int(p["pv_fft"]), overlap=int(p["pv_overlap"]), tail_s=p["tail_s"],
                  transient_db=6.0 if p["transient"] else 0.0)
        key = cache_key(self.src_hash, t, r, spans, pv, "render-v2", *[a for pr in timed for a in pr])
        x, sr, store, disp_t = self.x, self.sr, self.store, self.disp[0]
        span = self.state["analysis"]
        ap = self._ana_params()
        ap["hop"] = int(round((t[1] - t[0]) * sr))  # the effective analysis hop (may have been raised)
        refs = [(tr["center"], tr["search"], tr["f0"]) for tr in self.state["tracks"]
                if tr["enabled"] and not tr.get("drawn")]  # a tone only the user could see cannot be re-tracked

        def job(progress):
            path = store.cache_path(key)
            share = 0.4 if pitch and timed else 0.8  # of the progress bar, for each pass
            # cached: only the rewritten sample ranges are stored, one array per region (d: pitch, v: timing)
            z = np.load(path) if path.exists() else None
            y, tmap, new = x, None, {}
            if pitch and z is None:
                y, regions = correction.render(x, sr, t, r, spans, progress=lambda v: progress(share * v), **pv)
                new = dict(regions=np.array(regions, dtype=np.int64).reshape(-1, 2),
                           **{f"d{i}": y[a:b] for i, (a, b) in enumerate(regions)})
            elif pitch:
                regions = z["regions"].tolist()
                if regions == [[0, len(x)]]:  # the whole file (Flatten): no copy of x needed
                    y = z["d0"]
                else:
                    y = x.copy()
                    for i, (a, b) in enumerate(regions):
                        y[a:b] = z[f"d{i}"]
            if timed:
                # ponytail: with both kinds of stretch, x, the first pass and the result are all in memory at
                # once. Stream the second pass out of the first if that ever matters on long files.
                y, tmap, pieces = correction.varispeed(
                    y, sr, timed, progress=lambda v: progress(0.8 - share + share * v),
                    cached=z and [z[f"v{i}"] for i in range(sum(k.startswith("v") for k in z))])
                new.update({f"v{i}": piece for i, piece in enumerate(pieces)})
            if z is None:
                store.save_arrays(key, **new)
            else:
                z.close()
            progress(0.85)
            a0, a1 = span if tmap is None else np.interp(span, *tmap)
            with ThreadPoolExecutor(2) as ex:  # corrected display + residual analysis in parallel
                fd = ex.submit(A.display_spectrogram, y, sr)
                fa = ex.submit(A.stft_db, y, sr, t0=a0, t1=a1, **ap)
                disp, (t2, f2, db2) = fd.result(), fa.result()
            e_after = A.combine([A.track(f2, db2, c, s)[0] / f0 - 1 for c, s, f0 in refs]) if refs else None
            if tmap is not None:  # every plot keeps the time axis of the source: bring the result back onto it
                t_in, t_out = tmap
                if e_after is not None:
                    e_after = np.interp(t, np.interp(t2, t_out, t_in), e_after, left=np.nan, right=np.nan)
                td, fd, dbd = disp
                cols = np.rint(np.interp(np.interp(disp_t, t_in, t_out), td, np.arange(len(td)))).astype(int)
                disp = disp_t, fd, dbd[cols]
            return y, disp, e_after, tmap

        def done(res):
            self.y, self.disp_corr, self.e_after, self.tmap = res
            text = f"Corrected {len(every)} stretch{'es' * (len(every) != 1)}, {sum(b - a for a, b in every):.1f} s. "
            if self.e_after is None:
                text += "No tracked tone to measure the result with: compare the spectrograms and listen. "
            else:
                before, after, red = A.residual(t, self.e_comb, self.e_after, every)
                text += (f"Speed error there: {A.cents(before):.2f} → <b>{A.cents(after):.2f} cents RMS</b> "
                         f"(−{red:.1f} dB). ")
            grown = (len(self.y) - len(self.x)) / self.sr
            text += ("Length unchanged." if self.tmap is None else
                     f"Timing corrected: the file is now {abs(grown):.3f} s {'longer' if grown >= 0 else 'shorter'}.")
            self.residual_label.setText(text)
            self.corr_id = self.store.add_correction(self.pid, key, dict(params=pv, spans=spans, timing=every[len(spans):]),
                                                     self.store.cache_path(key))
            self._show_spectrogram()
            self._refresh_plots()

        self.run_task("Rendering", job, done)

    # ================================================================ step 3: listen and export
    def _listen_data(self):
        """(get(a, b), length, warped) for the chosen source. get is evaluated per playback block (no
        full-length difference); warped: the samples run on the time of the corrected file (see tmap)."""
        src, x, y = self.source.checkedId(), self.x, self.y
        if src and y is None:
            self._msg("No preview rendered yet: playing the original.")
            src = 0
        if src == 2 and self.tmap is not None:
            self._msg("No difference to listen to when the timing is corrected: original and corrected no "
                      "longer line up. Playing the original.")
            src = 0
        if src == 1:
            return (lambda a, b: y[a:b]), len(y), self.tmap is not None
        return (lambda a, b: x[a:b]) if src == 0 else (lambda a, b: x[a:b] - y[a:b]), len(x), False

    def toggle_play(self):
        if self.x is None:
            return
        if self.player.sink is not None:
            self.player.stop()
            self.timer.stop()
            self.plot.set_playhead(None)
            return
        if self.state["selection"]:
            t0, t1 = self._span()
        else:
            t0, t1 = max(self.plot.spec.vb.viewRange()[0][0], 0.0), self.duration
        self._play(t0, t1)

    def _play(self, t0, t1):
        """Play from t0 to t1, both on the time axis of the source."""
        get, length, warped = self._listen_data()
        self.playing = (warped, t1)
        a, b = np.interp((t0, t1), *self.tmap) if warped else (t0, t1)
        try:
            self.player.play(get, length, self.x.shape[1], self.sr, float(a), float(b),
                             self.loop.isChecked() and bool(self.state["selection"]))
        except RuntimeError as exc:
            self._warn(str(exc))
            return
        self.timer.start()

    def _play_pos(self):
        """The playhead on the time axis of the source, whichever audio is playing."""
        pos = self.player.position()
        return float(np.interp(pos, self.tmap[1], self.tmap[0])) if pos is not None and self.playing[0] else pos

    def _toggle_ab(self):
        self.source.button(0 if self.source.checkedId() else 1).setChecked(True)
        self._source_changed()

    def _source_changed(self):
        pos = self._play_pos()
        if pos is not None and pos < self.playing[1]:  # switch source at the current position
            self._play(pos, self.playing[1])

    def _tick(self):
        pos = self._play_pos()
        self.plot.set_playhead(pos)
        if pos is None:
            self.timer.stop()

    # ---- export
    def export(self):
        if self.y is None:
            self._msg("Press Correct first: the export writes the corrected preview.")
            return
        name = Path(self.store.project(self.pid)["source_path"]).stem + "_deflutter.wav"
        path, _ = QtWidgets.QFileDialog.getSaveFileName(self, "Export corrected audio", name,
                                                        "WAV (*.wav);;FLAC (*.flac)")
        if path:
            self.export_to(path)

    def export_to(self, path):
        path, bit = Path(path), self.params["bit_depth"]
        if path.suffix.lower() == ".flac" and bit == "32f":
            self._warn("FLAC does not support 32-bit float: choose 16 or 24 bit.")
            return
        y, sr = self.y, self.sr

        def done(clipped):
            self.store.add_export(self.pid, self.corr_id, path, path.suffix.lstrip(".").lower(), sr, bit)
            self._msg(f"Exported {path.name}" + (f" ({clipped} samples clipped)" if clipped else ""))

        self.run_task("Exporting", lambda progress: audio.export(path, y, sr, bit), done)

    def closeEvent(self, ev):
        self.player.stop()
        if self.task is not None:
            self.task.cancel.set()
        self.pool.waitForDone(5000)
        super().closeEvent(ev)
