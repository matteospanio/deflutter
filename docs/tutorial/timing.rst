Correcting the timing too
=========================

Pitch and timing
----------------

A tape that runs fast does two things at once: it raises the pitch, and it plays the music *early*.
At 2 % too fast, every second of the file holds 1.02 seconds of music.

Normally deflutter corrects the **pitch only**. The file keeps its length, and everything in it
stays at the same instant: the corrected file can be laid over the original, sample for sample, and
any other transfer of the same tape stays in step with it. The small timing error remains: a note
that came 20 ms early still comes 20 ms early, at the right pitch.

With **timing** on, a stretch is instead *replayed at the right speed*: where the tape ran fast the
audio is slowed down, where it ran slow it is sped up. Pitch and timing are corrected together, as
if the tape had been played back on a machine that follows its speed errors. The price is that the
stretch changes length: the file gets longer or shorter by the time the tape gained or lost.

Switching it on
---------------

- :guilabel:`Correct timing too`, under the table, sets every stretch at once, and is the value new
  stretches take.
- The :guilabel:`Timing` box of a row sets that stretch alone.

Then press :guilabel:`Correct`.

.. figure:: /img/timing.png
   :alt: Three stretches with their timing corrected

   Three stretches with their timing corrected: the file is now 0.021 s longer.

The result line ends with the change of length instead of *Length unchanged*.

What changes
------------

- **The length.** A stretch that ran fast grows, one that ran slow shrinks. Everything after it
  moves by that much; the audio around the stretches is still copied as it is, only shifted.
- **The plots stay on the time of the original file.** Selections, stretches, guides and the
  playback line do not move; the corrected spectrogram is drawn back onto the same axis, so the two
  can still be compared at a glance.
- **Difference** is no longer available as a listening source: original and corrected do not line
  up any more.
- **The nominal frequency matters more.** With timing on, f0 is the speed that counts as right: it
  sets the length as well as the pitch. If the tape has no stretch at the right speed, type the true
  frequency of the tone in the *f0* column (:doc:`long-tapes`).

Which to use
------------

.. list-table::
   :header-rows: 1
   :widths: 50 50

   * - Pitch only (the default)
     - Timing too
   * - The result must stay in step with the original or with another transfer.
     - The rhythm matters: a speed that drifts over a long stretch, music to be played along with.
   * - A few short accidents.
     - A tape that ran at the wrong speed for minutes.
   * - The length of the file must not change.
     - A length that changes is acceptable.

On a real 71-second transfer at 96 kHz whose speed error averaged 41 cents, correcting the pitch
alone left a timing error that grew to 0.65 s by the end of the file; with timing on, the file came
out 0.648 s longer and the error was gone.

For how it is done, see :doc:`/theory/timing`.
