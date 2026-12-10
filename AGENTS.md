# AGENTS.md

Notes for contributors and coding agents. **Keep them current.** When you change the architecture,
commands, invariants or measured numbers, or take a design decision, update the matching section in
the same change.

## What deflutter is

A desktop app that corrects wow, flutter and speed anomalies in audio. It tracks a reference tone
recorded with the program (pilot tone, bias leakage, hum) and divides every frequency by the measured
speed ratio. The duration is kept, unless a stretch is flagged to have its timing corrected as well:
then it is replayed at the right speed (varispeed).

- Stack: Python 3.12, PySide6 + pyqtgraph, NumPy/SciPy, and Rust kernels via PyO3 + maturin.
- License: GPL-3.0-or-later.
- Origin: the Italian *AFC Studio* design document (`docs.md` / `.docx` at the repo root, git-ignored).
  The user's decisions below override it.

## Layout

| Path | Contents |
|---|---|
| `deflutter/analysis.py` | STFT (`stft_db`, mono or multichannel input), candidates, tracking wrapper, f0, classification, detection, profiles (`fit_profile`), coherence; settings from the sample rate (`auto_params`), `leftover`; the curve drawn by hand (`hand_curve`, `hand_cut`, `hand_draw`, `hand_points`) and the quantised pencil (`quantize`, `pencil_step`) |
| `deflutter/correction.py` | Pitch only: region planning and resync curve around `_native.correct_region`. Pitch with timing: `varispeed` (plan, whole-sample lengths, time map, assembly) around `_native.varispeed` |
| `deflutter/audio.py` | Load, block-wise export, synthetic signals (`synth`, `PROFILES`) |
| `deflutter/store.py` | SQLite (projects, corrections, exports; state as JSON) and the `.npz` cache |
| `deflutter/plot.py` | pyqtgraph views: the tools (T select, P pencil, G grab, Z zoom) in `SelectViewBox`, guides pulled from the axes, the grid with a fixed step per axis (`GuideAxis.step`), snap, the pencil stroke shown as it will be kept (`_inked`) |
| `deflutter/ui.py` | Main window: `correct` (the one-button path), toolbar and selection bar, by hand (`_stroke`, `_act`, `_covered`, `_set_f0`), render, streaming playback (`_Stream`); the look (`PALETTE`, `STYLE`, `apply_style`) |
| `deflutter/guide.py` | `SETTINGS`: every setting's label, widget spec and plain-language help; `TOOLS` and `ACTIONS`: the same for the toolbar and the selection bar. The Advanced panel, the toolbars, the tooltips and the in-app quick guide (`html()`) are all built from them |
| `docs/mock/app.html` | Interactive mock of the whole app in one self-contained page (synthetic data and sound). The user approved it on 2026-12-10 and the by-hand tools of the app were built from it: kept as the design record, not app code. `app.html#check` runs a scripted session and writes the outcome in the page title |
| `docs/index.rst`, `docs/tutorial/`, `docs/manual/`, `docs/theory/` | The documentation (Sphinx, Read the Docs theme): a tutorial in nine chapters to read in order, a manual to look things up, and the signal processing with its formulas |
| `docs/conf.py` | Sphinx configuration. It also writes the reference of the settings, tools and actions (`docs/_gen/*.inc`, git-ignored) from `guide.py` and from `DEFAULTS` in `ui.py`, which it reads with `ast`: the build needs neither Qt nor the Rust extension |
| `docs/media.py` | Makes the pictures of the documentation: screenshots and GIFs of the real window, driven offscreen with real mouse events on synthetic recordings (`docs/img/`), and the matplotlib figures of the theory (`docs/fig/`). Both folders are committed |
| `.github/workflows/docs.yml` | Builds the documentation on every push and pull request, and publishes it on GitHub Pages from `main` |
| `native/core` | `deflutter-core`: tracker (`lib.rs`), pipelined phase vocoder (`vocoder.rs`) and windowed-sinc resampler (`varispeed.rs`). Pure Rust, **no pyo3**: the future Tauri app depends on it |
| `native/py` | PyO3 bindings: the `deflutter._native` module (GIL released) |
| `tests/test_deflutter.py` | Numerical tests on synthetic signals, plus one offscreen run of the window (skipped where Qt cannot load) |
| `tests/reference.py` | The original NumPy tracker and render, and the varispeed written straight from its formulas: the parity oracle for the Rust kernels |

## Commands

```sh
uv sync                        # deps + builds deflutter/_native*.so with maturin (needs cargo); rebuilds when .rs files change
uv run pytest -q               # ~8 s
uv run deflutter --smoke-test  # window + a render, then exit (CI runs it on every binary)
uv run deflutter [file]
uv run --group docs sphinx-build -W -b html docs docs/_build/html   # the documentation; warnings are errors
uv run --group docs python docs/media.py [act ...]   # its pictures, 1 min for all; acts: first steps hand manual figures
(cd native && cargo build -p deflutter-core && cargo clippy --release)
uv run --with pyinstaller pyinstaller --noconfirm --windowed --onefile --name deflutter \
  --paths . --collect-data pyqtgraph deflutter/__main__.py   # binary in dist/
```

**VS Code snap:** its integrated terminal sets `GSETTINGS_SCHEMA_DIR` and `XDG_DATA_DIRS` to the
snap's GSettings schemas. Any GTK3 app started from there, including Qt's gtk3 theme, aborts with
`… xsettings' does not contain a key named 'antialiasing'`. Either run from a normal terminal, or use
`env -u GSETTINGS_SCHEMA_DIR XDG_DATA_DIRS="$XDG_DATA_DIRS_VSCODE_SNAP_ORIG" uv run deflutter`.

**Documentation.** Run `docs/media.py` again when the window changes (same environment as above for the
VS Code snap, plus `QT_QPA_PLATFORM=offscreen`), look at the pictures, and commit them. It needs a
window of 1500×900: the toolbar takes about 1480 px, and on a narrower window its last buttons
(*Corrected*, zoom out full) go into the » popup. CI builds with `uv run --locked --only-group docs`,
which installs that group and not the app. The site is <https://matteospanio.github.io/deflutter/>
(GitHub Pages, source: GitHub Actions, switched on on 2026-12-10).

To release: bump the version in `pyproject.toml` and `deflutter/__init__.py`, then push a `vX.Y.Z` tag.
CI tests, builds the four binaries, smoke-tests them and publishes them. GitHub runners ship Rust.
The test job installs Qt's runtime libraries (libEGL and the others), so the test of the window runs
there; without them it is skipped (`importorskip(..., exc_type=ImportError)`: from pytest 9 an
`ImportError` is no longer a reason to skip by itself). Before tagging, run the CI workflow by hand on
`main` (*Run workflow*): it builds and smoke-tests the four binaries without releasing them.

## Invariants (do not break)

- **Model.** `e = f_obs / f0 − 1`, `r = 1 + ê`, `f_out = f_in / r`. The correction is global. A tape
  at `r` times its speed also squeezes `r` seconds of programme into one: programme time is `∫ r dt`.
- **Duration and timing.** Each stretch carries a `timing` flag (off by default).
  - Off: pitch only. The vocoder stays on the input frame grid and the sample count never changes
    (asserted in `render`).
  - On: the stretch is resampled along `r` by `correction.varispeed`, after the vocoder pass, which
    corrects pitch and timing together. It grows by `∫ ê dt`, rounded to a whole number of samples (a
    change to `r` under one part in a million), so that everything around it is copied bit for bit,
    only shifted.
- **One time axis.** Plots, selections, events, guides and the playhead stay on the time of the source
  file. `tmap` (knots in source and corrected seconds, straight lines between) converts: the
  corrected spectrogram and the residual are brought back onto the source axis, playback of the
  corrected audio is mapped both ways, and the *Difference* source is refused, since the two no
  longer line up.
- **Outside rendered regions**, the output is bit-identical to the input. After each event, the phase
  offset fades out over `tail_s`.
- **Stereo.** One phase trajectory on the channel sum, each channel keeping its own offset to it, so
  the stereo image is preserved. Varispeed reads every channel at the same positions.
- **Global-model gate.** An event is enabled automatically only if it is coherent, or unverified with
  no fixed tone contradicting it. Coherence compares curves (RMS distance from the per-frame median),
  not means. Flatten and Add-from-selection events are user decisions and are always enabled.
- **Rust parity.** The Rust kernels must stay equivalent to `tests/reference.py`: the tracker is
  bit-identical, the render and the varispeed agree within 1e-6. To change the algorithm, change both, or update the
  reference on purpose, and keep `test_rust_kernels_match_the_numpy_reference`.
- **`deflutter-core` has no Python dependency.**
- **`_update` runs on the GUI thread** on every edit. Keep it O(n) and vectorised: no GCV, no
  per-frame Python loops.
- **Correct never discards the user's work.** It only fills in what is missing: the analysis if there
  is none, the events if there are none, then the render. It does not re-analyse because the selection
  moved; only *Find tones* does, and that keeps what was drawn by hand.
- **By hand means by hand.** With something drawn and no tones searched for, Correct searches for
  none: it renders the drawing alone.
- **Automatic choice of what to correct.** Anomalies only, unless they would leave more than one cent
  RMS (`A.CENT`) of deviation outside them: then the whole range.
- **The pencil traces the signal.** `state["hand"]` is a list of pieces, `dict(pts=[[seconds,
  deviation], ...], f0)`, joined by straight segments (`hand_curve`). Where a piece exists it takes the
  place of the measured curve: `e_meas` is what the references measure, `e_comb` the same with the
  drawing over it, and everything downstream (thresholds, detection, profiles, render) reads `e_comb`.
  The stretches still decide what is corrected, with their fades, intensity and timing flag.
  - Pieces never overlap: a new stroke replaces what it covers (`hand_draw`, `hand_cut`).
  - Whatever is drawn ends up inside a stretch (`_covered`, called after every stroke and by Correct):
    a drawing outside the stretches widens the one it touches or gets one of its own.
  - Stretches are clipped to the frames where there is something to go by, references or drawing
    (`e_span`), so a line drawn over 12–19 s never corrects anything else.
  - A stroke on the spectrogram is read against the nominal frequency of the reference it is drawn on
    and remembers it (`f0`): when that f0 changes, the stroke stays on the tone (`_set_f0`). Away from
    every reference it creates one of kind *by hand* (`drawn`): a nominal frequency and nothing else,
    never tracked.
  - The frames drawn by hand are left out of the measured residual: there the user overruled the
    tracker, which would only repeat its mistake on the result.
  - The curves live on the frames of the analysis (`self.t`; before any analysis, the frames it would
    have over the whole file). The pencil does not draw outside them.
  - With nothing measured (by hand alone), the drawing is held past its two ends (`_update`), so that
    the fades of its stretch do not start and end the correction with a step.
- **One table for the settings.** A new setting goes in `guide.SETTINGS`, never as a hand-built widget;
  the toolbar switches (grid, snap, quantize, deviation pane) are settings too. Tools and selection
  actions go in `guide.TOOLS` and `guide.ACTIONS`. The manual prints the same tables, and
  `docs/conf.py` stops the build if a setting has no place in it: add the key to its `GROUPS`.
- **Playback.**
  - `_Stream.bytesAvailable` must answer more than 0 while audio is left: from Qt 6.9 the sink asks
    before it reads, and with the default answer of 0 it plays nothing and stops.
  - Space is Play wherever the focus is: the number boxes pass the key on (`eventFilter`).
- **The documentation shows synthetic recordings only.** The recordings of the user are private:
  their numbers may be quoted, their pictures and sound may not.

## Design decisions (the user's)

- The name is deflutter (formerly AFC Studio). Code and UI are in English.
- **The user is a restorer, not a DSP engineer, and an expert of iZotope RX** (2026-12-10). The UI
  must be simple, intuitive, pleasant and fast. Where RX has the same command, use its key, view or
  convention: Ctrl+L loop, Shift+B bypass (original / corrected), Ctrl+D deselect, Ctrl+0 zoom out
  full, Ctrl+= / Ctrl+- zoom, single-letter tools (T select, G grab, B brush, Z zoom), right-click on
  the frequency ruler for the scale, mel as the default scale. Reference:
  <https://s3.amazonaws.com/izotopedownloads/docs/rx8/en/keyboard-shortcut-guide/index.html>.
- One lean window and no settings dialog: a big **Correct** button, three short sections (reference
  tone, what to correct, listen and export), every setting in a collapsed *Advanced* box, and a quick
  guide docked in the window (F1). The SQLite schema is lean (projects, corrections, exports, plus
  JSON state and a `.npz` cache), not the design document's 10 normalised tables.
- **Three ways to work** (2026-12-10): fully automatic (Correct); automatic with every step open to
  inspection; by hand. Guides are pulled out of the axes as from the rulers of GIMP (frequency from
  the left, time from the bottom), they persist with the project, and selections, event edges and
  hand points snap to them.
- **Manual editing of the curve** (mock approved and built on 2026-12-10; the mock,
  `docs/mock/app.html`, stays as the design record). The restorers asked for a pencil in the deviation
  plot to reshape the correction curve at will, and for drawing the curve by hand over a grid on the
  spectrogram. The user's decisions:
  - the pencil draws freehand (drag) and in straight segments (Shift+click), on either plot;
  - no brush. A time selection plus an action instead, which is how RX retouches: Interpolate, Smooth,
    No correction, Reset to automatic (the list of the mock, accepted with it);
  - both grids: a fixed one whose spacing the user sets per axis (time, frequency, cents), and the
    guides pulled from the rulers;
  - the tools have icons;
  - the pencil traces the signal, which is then straightened onto the nominal line; it does not draw
    the desired result. A drawn result would still need an automatic measurement of where the tone
    is, and would fail where that measurement fails;
  - by hand means by hand: in manual work the user decides which signal to correct and how, not an
    algorithm. Correct after drawing with no tones found renders the drawing alone;
  - the pencil is quantized, because freehand drawing is hard and noisy: a stroke becomes points one
    step apart, each the average of the stroke around it, joined by straight lines. The step follows
    the zoom (the round number under 10 px) or is the grid's time step when one is set;
  - the deviation pane can be hidden; the pencil replaces the earlier point-by-point *Draw by hand*
    and *Edit by hand*, which were never released (projects that used them are converted on opening).

  Where the app departs from the mock (Claude's choices, the user has not reviewed them):
  - the drawing replaces the *measured* curve, not the final correction, so the fades, the intensity
    and the timing flag of the stretch still apply to it;
  - *No correction* takes the selection out of the stretches (the audio there is really untouched)
    instead of drawing a zero curve; *Reset to automatic* therefore does not bring it back, Undo or
    *Add selection* do;
  - *Smooth* is a Gaussian of 0.15 s (`SMOOTH_S`), stronger at every press;
  - the Zoom tool zooms into a rectangle (time and frequency), not into a time range only;
  - Shift+B switches the spectrogram and the listening source together;
  - the readout does not show the correction under the cursor;
  - a selection can be 0.1 s short (it was 0.5 s), and the warning about the range the tones were
    found on appears only when the selection reaches outside it.
- **The look** (2026-12-10: the user found the mock better looking than the app). The dark look of
  the mock: Fusion, one palette and one style sheet (`PALETTE`, `STYLE`), orange (`ACCENT`) for
  Correct, for the tool in use and for the switches that are on, a blue-grey selection bar, the legend
  of the deviation plot as its title, tables as tall as their rows. Claude's choices within that, the
  user has not reviewed them:
  - the tick of the check boxes is a PNG written to the temporary folder at every start, because a
    style sheet takes its images from files only;
  - both plots have a left ruler of 60 px, so that their time axes line up to the pixel;
  - the last column of a table stretches (`QHeaderView.Stretch`, not `setStretchLastSection`, which
    kept it 100 px wide and brought a scroll bar).
- **Documentation** (2026-12-10, asked by the user): Sphinx with the Read the Docs theme, hosted on
  GitHub Pages. It explains the correction from the analytical and DSP side, and has a tutorial and
  guide to the app with all the ways of working and every setting, the chapters building on each
  other, with many screenshots and animations. Claude's choices, the user has not reviewed them:
  - three parts: the tutorial, a separate manual to look things up (the user offered the choice), and
    the theory;
  - in English, as the app;
  - the reference of the settings is generated from `guide.SETTINGS`, so it cannot drift from the
    window;
  - the old screenshots of the README (`docs/screenshots/`, the old window on the user's recording)
    were removed, and the README now sends to the site for the user guide.
- **What RX itself does** (RX 8 documentation, checked 2026-12-10): one combined spectrogram and
  waveform display; retouching is a selection followed by a module. Its Wow & Flutter module is
  automatic and has no editable curve. The only editable pitch curve is the node contour of Variable
  Pitch, inside the module window (click adds a node, drag moves it, drag out removes it).
- **What Celemony Capstan does** (Sound On Sound review, 2012, read 2026-12-10): two panes, the
  waveform with an intensity curve and a smoothing curve edited through nodes, and below it the
  detected speed variation against the average pitch. The correction curve can be drawn by hand. The
  correction is varispeed followed by sample-rate conversion; the length stays the same because the
  average pitch is the reference, and changes only if the user enters an absolute tuning.
- **Timing: varispeed, by a flag on each stretch** (2026-12-10, after a restorer asked whether the
  time could be corrected too). A speed error is a pitch error and a timing error at once, and the
  phase vocoder removes the first only: on `Test_Matteo.wav` it leaves 648 ms of timing error over
  71 s. The *Timing* column of the events table sets one stretch; the *Correct timing too* checkbox
  sets them all and is the value new stretches take. Off by default (Claude's choice, so that nothing
  changes for existing projects; the user has not said which default he wants). With timing on, f0
  sets the length as well as the pitch: it is the speed that counts as right.
- Settings are chosen automatically (analysis slices of about 85 ms from the sample rate, thresholds
  from the noise of the curve, smoothing from the window) rather than searched for; *Reset to
  automatic* restores them.
- A dragged selection limits everything: analysis, f0, detection, Flatten and correction.
- The spectrogram scale is linear, log or mel.
- **Continuous wow** (user reports, 30-minute tapes): handled by **Flatten**, one
  profile over the selection with no thresholds, not by an adaptive detector. Without a stable stretch,
  f0 is the median speed. *Keep drift* optionally keeps slow speed changes.
- Wow estimated from the music itself, without a reference tone, is out of scope.
- Native code is Rust (PyO3 + maturin), chosen over Numba and C++.
- **Staged migration to Tauri** (see the roadmap). The Python/Qt app keeps shipping meanwhile.

## Performance and memory

Measured on the dev laptop (Intel i5-1235U, 15 W, 2 P-cores + 8 E-cores, 14 GB RAM):

- **Render** (stereo, pv_fft 4096): about 130–150 µs per frame, about 45 s for 30 min at 96 kHz.
  At 192 kHz, 10 min take 34 s, so about 100 s for 30 min. The original NumPy render took about
  800 µs per stereo frame.
- **Tracker:** 7–25× faster than NumPy, 4–18 ms per tone on 71 s at 96 kHz. Candidates are tracked in
  parallel threads.
- **Varispeed** (64 taps at ratio 1, all cores): 65–77 ns per output frame. Stereo at 192 kHz: 120 s
  in 1.75 s, so about 26 s for 30 min. `Test_Matteo.wav` whole file, render job included: 1.1 s.
  10 min at 192 kHz stereo, whole file with timing: render job 30 s (cache write and re-analysis of
  the result included), 12.22 → 0.18 cents RMS, peak RSS 3.3 GB.
- **10 min at 192 kHz stereo, end to end:**
  - open 2 s;
  - analyze 9 s;
  - Flatten + `_update` 0.1 s;
  - render job 42–45 s, including the re-analysis of the result;
  - export 18 s;
  - peak RSS 3.6 GB.
- **Memory:**
  - the file is held as float32, and a second copy once a preview is rendered;
  - with pitch-only and timed stretches in the same render, a third copy exists while it runs (the
    source, the vocoder pass, the result);
  - the analysis STFT is capped at `max_cells` = 200M float16 cells (0.4 GB) by raising the hop, and
    the UI says so;
  - render, playback and export all stream in blocks;
  - 30 min at 192 kHz stereo peaks at about 7 GB.
- **Where the time goes:**
  - in the vocoder, per-bin `atan2`, `sincos` and `hypot` dominate, at about 50 ns each on this CPU.
    The sequential recursion takes 15–30 µs per frame. Hence the 3-stage pipeline (analyse block i+1 ∥
    recurse block i ∥ synthesise and overlap-add block i−1);
  - `rint` uses the 1.5·2⁵² trick because `round_ties_even` is a libm call on baseline x86-64.
- **Possible gains:**
  - export is bound by libsndfile's float→PCM24 conversion (about 38 MB/s); converting to int32
    ourselves would help;
  - the display spectrogram of long files is coarse (6000 columns).

## Test assets

- **Synthetic:** `audio.synth(PROFILES[...])`, with the profiles step, gaussian, ramp, multi and wow
  (continuous).
- **`Test_Matteo.wav`** (the user's real recording, 96 kHz mono, 71 s, git-ignored). Re-check it after
  every DSP change. Expected:
  - references at 16184.5 and 32362.1 Hz are *moving*; those at 23040, 30720, 38400 and 46858 Hz are
    *fixed*;
  - Only anomalies (Detect) finds 4 coherent anomalies, residual 63.43 → 0.58 cents RMS (−40.9 dB);
  - Whole selection (Flatten) on the whole file: 40.90 → 0.33 cents RMS (−41.9 dB);
  - **Correct** from a fresh project must choose the whole selection (1.54 cents RMS are left outside
    the anomalies) and report 40.90 → 0.33;
  - by hand alone, no tones searched for: the 16184.5 Hz tone traced on the spectrogram by a steady
    hand (the tracked curve, quantised) with one point every 0.5, 0.2 and 0.05 s, then Correct, leaves
    1.49, 0.50 and 0.41 cents RMS of the 40.90 (measured by tracking the result);
  - with *Correct timing too*, whole file: 40.90 → 0.25 cents RMS (−44.2 dB) and the file 0.648 s
    longer (71.628 s). Only anomalies with the first stretch timed: 63.43 → 0.54 cents RMS, 0.462 s
    longer.
- **`Test_Matteo_deflutter.wav`** (git-ignored): the user's own export of the above, made with Detect.
  It is why Correct exists: 1.98 cents RMS and up to 13 cents are left, at the edges of the events
  (around 22, 32 and 52 s) and between them. A check for regressions of the automatic choice.
- **The demo tapes of the documentation** (`docs/media.py`: `tape(kind, alone, glitch)`; the act
  `tapes` writes them to `demo/`). 40 s, 48 kHz stereo: a tune of notes with vibrato, tones recorded
  with it at 15 625 Hz and 19 kHz, a fixed tone at 17.5 kHz, noise at −66 dB. Expected in the window:
  - *tape* (continuous wow and two accidents): Correct chooses the whole selection, 9.48 → 0.07 cents
    RMS (−42.9 dB); 2 moving tones and 1 fixed;
  - *steady* (three accidents): Only anomalies finds 3 coherent stretches, 17.65 → 0.10 cents RMS
    (−45.1 dB); with timing 17.65 → 0.03 and 0.021 s longer;
  - *alone* (only the 15 625 Hz tone moves): every stretch is *unverified* and off, with the 19 kHz
    tone ticked *incoherent*;
  - the notes need their vibrato. Pure sustained notes follow the speed like a pilot does, and their
    partials passed as *moving* references (valid fraction 0.62–0.67, just over the 0.6 of the
    classifier): the automatic correction then got worse, 14.62 → 23.67 cents. On `Test_Matteo.wav`
    the pilots are valid for 0.96 or more and the music is *unstable*, so the classifier was left as
    it is.
- **The window, offscreen:** `tests/test_deflutter.py::test_window_corrects_in_one_click_and_by_hand`
  shows how to drive it (`correct()`, `_act()`, `_stroke()`, `plot._inked()`, guides, grid). For real
  mouse events (`docs/media.py` has the helpers), build `QMouseEvent`s on `plot.viewport()`:
  - wait 13 ms between moves: pyqtgraph drops mouse moves faster than 100 Hz;
  - `QTest.mouseDClick` is not taken as a double click: send a click, then a hand-built
    `MouseButtonDblClick` and its release;
  - with the grid on, `AxisItem.boundingRect()` covers the plot: find a point on a ruler from its
    `geometry()`;
  - context menus block in `menu.exec`: act on them from a `QTimer.singleShot`, through
    `app.activePopupWidget()`.
- **Long files:** write a streaming generator (10-second chunks with `sf.SoundFile`):
  - growing continuous wow (0.3 → 2 %, 0.2–1.4 Hz) applied to tones at 440 Hz–2.5 kHz and pilots at
    17.2 and 34.4 kHz;
  - fixed tones at 23.04, 30.72 and 38.4 kHz;
  - noise at −70 dB.

  Drive `MainWindow` offscreen (`QT_QPA_PLATFORM=offscreen`, `wait_idle()`) through
  open → analyze → `_flatten` → render → `export_to`, under `/usr/bin/time -v`. On the dev machine,
  `/tmp` is tmpfs (RAM): write large files to `build/` (git-ignored).

## Roadmap

1. **Tauri migration, staged.**
   - Grow `deflutter-core` until the Python layer is thin:
     - STFT (`realfft` is already a dependency);
     - candidates (percentile, median filter, `find_peaks`);
     - f0, classification, detection, the profile low-pass and coherence;
     - audio I/O (symphonia; Opus needs the libopus adapter; `flacenc` for FLAC);
     - playback (`cpal`);
     - SQLite (`rusqlite`).
   - Then a TS frontend: a WebGL spectrogram with tiles at several zoom levels, plus a non-WebGL
     fallback, because WebKitGTK on Linux can fall back to software WebGL silently; uPlot for the
     deviation plot; the six-step panel.
   - Then move the parity tests to `cargo test`.
2. Not implemented yet:
   - the pencil outside the range the tones were found on (the curves live on the analysis frames);
   - the correction under the cursor in the status bar;
   - a toolbar that fits a window narrower than 1480 px without hiding its last buttons;
   - an automatic search of the analysis settings (today a rule from the sample rate; at 96 kHz, 4096
     and 8192 both work on `Test_Matteo.wav`, 2048 and 16384 pick wrong tones);
   - a settings dialog;
   - resampling or channel changes on export;
   - automatic cache cleanup (the render cache of a long file is several GB).
