"""Every setting in one table (label, widget, plain-language help) and the quick guide built from it.

The window builds its Advanced panel and its tooltips from SETTINGS, and the guide prints the same
text, so the three cannot drift apart. No Qt here.
"""

# key -> (label, widget, help). Widget: a list = choices, a bool = checkbox,
# a tuple = number (min, max, step, decimals, suffix[, text shown instead of the minimum]).
SETTINGS = {
    "fmin": ("Band min", (0, 200000, 10, 1, " Hz"),
             "Lowest frequency searched for reference tones. Raise it to ignore hum and rumble."),
    "fmax": ("Band max", (0, 200000, 100, 1, " Hz", "Nyquist"),
             "Highest frequency searched. Nyquist means everything in the file. Lower it to ignore "
             "tones above the one you want, and to keep long files finely measured."),
    "n_fft": ("Slice length (FFT)", [2048, 4096, 8192, 16384, 32768],
              "How much audio each speed measurement looks at. Longer: finds weak tones and tells "
              "close tones apart, but blurs fast flutter. Shorter: follows fast flutter, but needs "
              "a strong tone. Automatic: about 85 ms of audio."),
    "hop": ("Step (hop)", [128, 256, 512, 1024, 2048],
            "Distance between two measurements. Smaller: a finer speed curve and a slower analysis. "
            "Automatic: one eighth of the slice."),
    "window": ("Window", ["hann", "blackmanharris"],
               "Shape of each slice. hann suits most files. blackmanharris helps when a weak tone "
               "sits next to a much louder one."),
    "prominence": ("Min prominence", (1, 60, 1, 1, " dB"),
                   "How far a tone must stand out from its surroundings to be proposed as a "
                   "reference. Lower it if your tone is not found; raise it if too many are."),
    "k_on": ("Trigger", (0.5, 50, 0.5, 1, " × σ"),
             "How large a speed error must be to count as an anomaly, in multiples of the normal "
             "jitter of the curve (outer dashed lines). Lower: catches smaller anomalies; too "
             "low: false alarms."),
    "k_off": ("Release", (0.5, 50, 0.5, 1, " × σ"),
              "An anomaly lasts until the error falls back under this level (inner dashed lines). "
              "Lower: longer anomalies that include their slow tails."),
    "min_dur_ms": ("Min duration", (0, 10000, 10, 0, " ms"),
                   "Shorter excursions are ignored. Raise it to skip clicks and tracking glitches."),
    "gap_ms": ("Gap fill", (0, 10000, 50, 0, " ms"), "Anomalies closer than this are merged into one."),
    "roll_ms": ("Fade in/out", (0, 5000, 10, 0, " ms"),
                "Time added before and after each anomaly, over which the correction fades in and out."),
    "smooth_ms": ("Smoothing", (0, 5000, 10, 0, " ms", "auto"),
                  "Irons out the correction curve (orange). auto removes only what the analysis "
                  "cannot measure. Raise it if the curve looks jagged, or to round a line drawn by "
                  "hand; too high and fast flutter is no longer corrected."),
    "drift_s": ("Keep drift", (0, 600, 5, 0, " s", "off"),
                "off: every speed error is corrected. Otherwise speed changes slower than this are "
                "kept, and only the faster wow and flutter is removed."),
    "coh_tol": ("Agreement", (1, 200, 5, 0, " %"),
                "How closely two references must agree for an anomaly to be trusted as a real "
                "speed change. An anomaly that only one of them shows is left switched off."),
    "pv_fft": ("Slice length (FFT)", [1024, 2048, 4096, 8192],
               "Slice length of the pitch correction. 4096 suits most material. Longer: cleaner on "
               "sustained sounds. Shorter: crisper on percussive material."),
    "pv_overlap": ("Overlap", [4, 8, 16], "Higher: a smoother result and a slower render."),
    "transient": ("Keep attacks sharp", True,
                  "Keeps plucks, drums and clicks sharp instead of smearing them."),
    "tail_s": ("Resync time", (0.1, 10, 0.1, 2, " s"),
               "After each corrected stretch, the time taken to slide back in step with the "
               "original, so the untouched audio stays bit-identical."),
    "timing": ("Correct timing too", False,
               "A tape that runs fast also plays the music early: a speed error is a timing error as "
               "well as a pitch error. Off: only the pitch is corrected, and the file keeps its length "
               "and stays in step with the original. On: each corrected stretch is replayed at the "
               "right speed, which fixes pitch and timing together and changes the length of the file. "
               "This box sets every stretch at once; the Timing column of the table sets a single one."),
    "freq_scale": ("Frequency scale", ["linear", "log", "mel"],
                   "Vertical scale of the spectrogram. log shows the whole range, linear suits "
                   "high pilot tones, mel is in between."),
    "dyn_range": ("Contrast", (20, 160, 10, 0, " dB"),
                  "How many dB under the loudest sound are still shown. Raise it to reveal weak tones."),
    "bit_depth": ("Bit depth", ["16", "24", "32f"],
                  "Format of the exported file. 24 suits archival masters; 32f cannot clip."),
}

# the Advanced panel, top to bottom
GROUPS = [
    ("Display", ["freq_scale", "dyn_range"]),
    ("Finding the tone", ["fmin", "fmax", "n_fft", "hop", "window", "prominence"]),
    ("Finding anomalies", ["k_on", "k_off", "min_dur_ms", "gap_ms", "roll_ms", "coh_tol"]),
    ("Correction curve", ["smooth_ms", "drift_s"]),
    ("Pitch correction", ["pv_fft", "pv_overlap", "transient", "tail_s"]),
]

_INTRO = """
<h2>What deflutter does</h2>
<p>A tape that runs unsteadily bends every sound by the same percentage at the same moment. A tone
that should stay still (a pilot tone, bias leakage, mains hum) shows that bending as a wobbly line on
the spectrogram. deflutter measures how that line wobbles and un-bends the whole recording by the
same amount. The length of the recording does not change.</p>

<h2>1 · Automatic: three clicks</h2>
<ol>
<li>Drop an audio file on the window.</li>
<li>Press <b>Correct</b>. deflutter finds the reference tones, decides what to correct and renders a
preview. Under the button it reports how much speed error is left.</li>
<li>Listen with <b>Space</b>, switch original / corrected with <b>Shift+B</b>, then <b>Export</b>
(Ctrl+E).</li>
</ol>
<p>Drag on the plots first if you only want to work on a part of the file. <b>Correct</b> never throws
away what you did by hand: it only fills in the steps that are missing.</p>

<h2>2 · Reading the picture</h2>
<ul>
<li><b>Spectrogram</b> (top): coloured lines follow the reference tones; each dashed line is where
that tone should be (its nominal frequency, f0).</li>
<li><b>Deviation</b> (bottom), in cents (100 cents = 1 semitone, 17 cents ≈ 1 % of speed):
white is the measured speed error, <span style="color:#ff961e">orange</span> is what will be
corrected, <span style="color:#5ae678">green</span> is what is left after the correction. A good
result is a green line lying on zero.</li>
<li><b>References table</b>: <i>moving</i> tones carry the speed error and are used;
<i>fixed</i> tones were added after the recording and are ignored. Untick a tone you do not trust.</li>
</ul>

<h2>3 · What to correct</h2>
<ul>
<li><b>Whole selection</b>: the speed curve is flattened everywhere. For tapes that wobble all the
time.</li>
<li><b>Only anomalies</b>: only the stretches where the speed clearly leaves its normal range are
corrected; the rest stays bit-identical to the original. For recordings that are steady apart from a
few accidents.</li>
</ul>
<p><b>Correct</b> chooses between the two by itself: anomalies only, unless that would leave more than
1 cent of wobble behind. Each stretch can be switched off, resized by dragging its orange edges, or
scaled with <i>Intensity</i>.</p>
<p><b>Timing.</b> A tape that runs fast raises the pitch and also plays the music early. Normally
deflutter corrects the pitch only, so the file keeps its length and stays in step with the original.
Tick <b>Correct timing too</b> (or the <i>Timing</i> box of one stretch) and that stretch is replayed
at the right speed instead: pitch and timing are fixed together, and the file gets longer or shorter
by the time the tape gained or lost. How much depends on the nominal frequency (f0) of the reference:
it is the speed that counts as right. The plots keep the time of the original file.</p>

<h2>4 · By hand</h2>
<p><b>Guides.</b> As with the rulers of an image editor, drag from the frequency axis (left) or the
time axis (bottom) into the plot to pull out a guide line. Put a frequency guide where a tone should
be to see how far it strays: the status bar shows the distance from the nearest guide in cents.
Selections, anomaly edges and hand-drawn points snap to guides. Drag a guide to move it, drag it off
the plot to delete it; right-click a frequency guide to make it the nominal frequency of the nearest
reference.</p>
<p><b>Drawing the line.</b> Press <b>Draw by hand</b> (P), then click along the tone on the
spectrogram: every click adds a point and the line runs straight between points. Drag a point to
move it, right-click it to remove it. Start and end the line where the speed is right. Press T or
Esc when you are done, then <b>Correct</b>.</p>
<p><b>Fixing the automatic line.</b> Select a reference in the table and press <b>Edit by hand</b>:
the tracked line becomes points you can drag wherever the automatic tracking went wrong.</p>
<p><b>Adding a tone yourself.</b> Double-click a tone on the spectrogram and deflutter follows it
from there.</p>
<p>Zoom the frequency axis (mouse wheel over it) before drawing: a wobble of 1 % is a hair's breadth
on the full scale. Everything can be undone with Ctrl+Z.</p>

<h2>5 · Settings</h2>
<p>You rarely need them: the analysis settings are chosen from the sample rate when a file is opened,
the detection thresholds adapt to how noisy the speed curve is, and <i>Smoothing</i> is automatic.
<b>Reset to automatic</b> brings all of that back. Changes to the detection and curve settings show
at once in the deviation plot, so the way to tune one is to move it and watch the orange curve.</p>
"""

_KEYS = """
<h2>Mouse and keyboard</h2>
<p>The keys are those of iZotope RX wherever it has the same command.</p>
<table cellpadding="3">
<tr><td>Select a time range</td><td>drag on either plot; drag its edges to adjust</td></tr>
<tr><td>Pull out a guide</td><td>drag from the frequency or time axis into the plot</td></tr>
<tr><td>Zoom</td><td>mouse wheel or right-drag; over an axis, that axis only; Ctrl+= / Ctrl+-
(time), Ctrl+Shift+Up / Down (frequency)</td></tr>
<tr><td>Zoom to selection / out full</td><td>Ctrl+\\ / Ctrl+0</td></tr>
<tr><td>Pan</td><td>middle-drag</td></tr>
<tr><td>Frequency scale</td><td>right-click the frequency axis</td></tr>
<tr><td>Follow a tone automatically</td><td>double-click it</td></tr>
<tr><td>Draw by hand / back to selecting</td><td>P, then click; drag a point; right-click removes it / T</td></tr>
<tr><td>Correct</td><td>Ctrl+R</td></tr>
<tr><td>Play / original–corrected / loop</td><td>Space / Shift+B / Ctrl+L</td></tr>
<tr><td>Select all / deselect</td><td>Ctrl+A / Ctrl+D or Esc</td></tr>
<tr><td>Undo / redo</td><td>Ctrl+Z / Ctrl+Y</td></tr>
<tr><td>Open / export</td><td>Ctrl+O / Ctrl+E</td></tr>
</table>
"""


def html():
    rows = []
    for title, keys in GROUPS + [("What to correct", ["timing"]), ("Export", ["bit_depth"])]:
        rows.append(f"<h3>{title}</h3><table cellpadding='3'>")
        rows += [f"<tr><td><b>{SETTINGS[k][0]}</b></td><td>{SETTINGS[k][2]}</td></tr>" for k in keys]
        rows.append("</table>")
    return _INTRO + "".join(rows) + _KEYS
