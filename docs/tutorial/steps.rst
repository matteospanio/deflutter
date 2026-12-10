Step by step
============

:guilabel:`Correct` runs three steps. Each of them is also a button of its own, and what it produced
can be inspected and changed before going on. This chapter goes through them on *steady*, a
recording that runs at the right speed apart from three accidents.

Step 1: the reference tones
---------------------------

Press :guilabel:`Find tones`.

.. figure:: /img/find_tones.gif
   :alt: Find tones: the tones appear in the table and on the spectrogram

   **Find tones** searches the recording (or the selection) for steady tones and follows them.

.. figure:: /img/tones_table.png
   :alt: The table of the reference tones

   The tones that were found.

Each row of the table is a tone:

.. list-table::
   :widths: 16 84

   * - On
     - Ticked: this tone takes part in measuring the speed. The coloured square is the colour of
       its line on the plots.
   * - f0 (Hz)
     - Its nominal frequency: where the tone sits when the speed is right. deflutter takes it from
       the stretches where the tone rests. Double-click the cell to type the true value if you
       know it.
   * - Search ±%
     - How far from its starting frequency the tone may be followed. Lower it if the line jumps
       onto a neighbouring tone.
   * - Type
     - *moving*: the tone shows real excursions, so it carries the speed error. *fixed*: it never
       moves. *by hand*: you traced it with the pencil (:doc:`by-hand`).
   * - Conf
     - Confidence: how far the tone stands above the noise around it, in dB.
   * - Peak
     - Its largest deviation, in cents.

Only the *moving* tones are ticked. A *fixed* tone in a recording whose other tones move was added
after the recording, typically by the playback machine or the converter: it never went through the
faulty transport, so it says nothing about the speed. Here the 17.5 kHz tone is one of those.

The correction is the same for every sound in the recording, the fixed tones included: where the
moving tones are straightened, a fixed tone gets bent the other way. That is what the animation of
the previous chapter showed.

To change the list:

- **untick** a tone you do not trust;
- **double-click a tone on the spectrogram** to follow it, starting from where you clicked:

  .. figure:: /img/follow.gif
     :alt: Double-clicking a tone on the spectrogram adds it to the table

     Double-click a tone to follow it.

- select rows and press :guilabel:`Remove`;
- :guilabel:`Re-estimate f0` computes the nominal frequency of the selected rows again.

.. note::

   deflutter learns the nominal frequency of a tone from the moments where it rests. If you search
   a selection, include some audio where the speed is right; if there is none, type the true
   frequency in the *f0* column.

Step 2: what to correct
-----------------------

The buttons of section 2 choose the stretches to correct. There are two ways, for two kinds of
recording.

Only anomalies
^^^^^^^^^^^^^^

Press :guilabel:`Only anomalies`.

.. figure:: /img/anomalies.png
   :alt: Three anomalies found on a steady recording

   Three anomalies on a recording that is steady otherwise.

deflutter looks for the stretches where the speed clearly leaves its normal range. The two pairs of
dashed lines in the deviation plot are the levels it uses: an anomaly **starts** when the error
crosses the outer lines and **lasts** until it falls back inside the inner ones. Each anomaly found
is shaded on both plots and gets a row in the table.

Outside these stretches the audio is not touched at all: the corrected file is identical to the
original there, sample for sample. This is the right choice for a recording that is steady apart
from a few accidents.

Whole selection
^^^^^^^^^^^^^^^

A tape that wobbles all the time has no "normal range" to leave. On the recording of the first
chapters, :guilabel:`Only anomalies` finds the two accidents, and warns:

.. figure:: /img/wobble_anomalies.png
   :alt: Two anomalies on a tape that also wobbles between them

   *2 anomalies detected. The speed also wobbles between them: use Whole selection.*

:guilabel:`Whole selection` corrects everything instead: one stretch covering the selection, or the
whole file if nothing is selected, with the speed curve flattened all along it.

.. figure:: /img/whole.png
   :alt: One stretch over the whole recording

   **Whole selection**: one stretch, the whole curve.

How Correct chooses
^^^^^^^^^^^^^^^^^^^

:guilabel:`Correct` takes the anomalies only, unless the wobble they leave behind is more than one
cent on average: then it takes the whole selection. It makes this choice only when the table is
empty. Once there are stretches in it, yours or its own, it renders those.

Step 2, continued: the stretches
--------------------------------

.. figure:: /img/stretches_table.png
   :alt: The table of the stretches

   One row for each stretch.

.. list-table::
   :widths: 16 84

   * - On
     - Unticked: the stretch is left as it is on the tape.
   * - Timing
     - Ticked: the timing of the stretch is corrected with its pitch (:doc:`timing`).
   * - Start, End
     - Its limits in seconds. Double-click a cell to type a value.
   * - Peak
     - The largest correction inside it, in cents.
   * - Check
     - Whether the tones agree that this is a speed error (below).
   * - Intensity
     - How much of the correction is applied: 1 is all of it, 0.5 half.

Double-click the *Peak* or *Check* cell of a row to zoom on its stretch. The edges of a stretch can
also be dragged on the plots:

.. figure:: /img/edges.gif
   :alt: Dragging the edge of a stretch

   Drag the orange edge of a stretch to resize it.

To correct a stretch that was not found, select it and press :guilabel:`Add selection`. Select rows
and press :guilabel:`Delete` to remove stretches. Everything can be undone with :kbd:`Ctrl+Z`.

The check: is it really a speed error?
--------------------------------------

A speed error moves **every** tone recorded on the tape by the same percentage. If one tone moves
and another stays put, something else is going on (an instrument gliding, an oscillator drifting),
and correcting the whole recording for it would do harm. The *Check* column says what deflutter
found, and it leaves switched off the stretches it does not trust.

.. list-table::
   :widths: 18 82

   * - coherent (green)
     - Two or more tones follow the same curve: a speed error. Switched on.
   * - unverified (amber)
     - Only one tone to go by. Switched on, unless a *fixed* tone stays put while this one moves.
   * - incoherent (red)
     - The ticked tones disagree. Switched off.
   * - by hand
     - Drawn by hand, with no tone to check it against. Switched on: it is your decision.

Rest the mouse on a cell of the column to read the details.

.. figure:: /img/unverified_table.png
   :alt: Unverified anomalies, left switched off

   Here only the 15 625 Hz tone moves, while two others stay put: the anomalies are *unverified*
   and switched off. Pressing **Correct** on this recording reports *Nothing is switched on in the
   What to correct table*.

.. figure:: /img/incoherent_table.png
   :alt: Incoherent anomalies

   With a tone that does not move ticked as well, the anomalies become *incoherent*.

You have the last word: tick the *On* box of a stretch, or press :guilabel:`Enable all`, and it is
corrected whatever its check. A stretch made with :guilabel:`Whole selection` or
:guilabel:`Add selection` is always switched on, since you asked for it.

Shaping the correction
----------------------

The orange curve is what gets removed. Four settings shape it, and the plot follows them as you
move them, so the way to tune one is to change it and watch the orange curve.

:ref:`Smoothing <set-smooth_ms>`
    Irons the curve out. Left on *auto*, it removes only what the measurement cannot resolve.
    Raise it if the curve looks jagged.

    .. figure:: /img/smoothing.png
       :alt: The correction with a smoothing of 400 ms

       With 400 ms of smoothing the orange curve no longer follows the fast wobble (white).

:ref:`Keep drift <set-drift_s>`
    Keeps the slow changes of speed and removes only the faster wow and flutter.

    .. figure:: /img/keep_drift.png
       :alt: The correction with Keep drift at 5 seconds

       With *Keep drift* at 5 s, only what changes faster than that is corrected.

:ref:`Fade in/out <set-roll_ms>`
    The time over which the correction comes in before an anomaly and goes out after it.

Intensity (in the table)
    Scales the correction of one stretch.

The settings that find the anomalies (:ref:`Trigger <set-k_on>`, :ref:`Release <set-k_off>`,
:ref:`Min duration <set-min_dur_ms>`, :ref:`Gap fill <set-gap_ms>`) are described in
:doc:`/manual/settings`.

Step 3: the preview
-------------------

Press :guilabel:`Correct`. With tones in the first table and stretches in the second, it has only
the preview left to render:

.. figure:: /img/anomalies_corrected.png
   :alt: The three anomalies corrected

   The three anomalies corrected: 17.65 → 0.10 cents RMS inside them, nothing touched outside.

After any change the line under the button says *Edited since the last preview: press Correct to
update it*.
