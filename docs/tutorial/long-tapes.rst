Continuous wow and long tapes
=============================

A tape that never rests
-----------------------

Some tapes wobble from the first second to the last. On such a recording:

- there are no "anomalies" to find: the wobble *is* the normal state of the tape. Use
  :guilabel:`Whole selection`, which flattens the speed curve all along the selection.
  :guilabel:`Correct` makes this choice by itself (:doc:`steps`);
- there may be no stretch at the right speed to learn the nominal frequency from. deflutter then
  takes the **median speed** as the right one: the wobble is removed around the average pitch of
  the recording. If you know the true frequency of the tone, type it in the *f0* column: the whole
  recording is then brought to that pitch.

Keeping the slow drift
----------------------

Sometimes only the wobble should go, and a slow change of speed should stay: because it belongs to
the performance, or because the pitch must not move against another source.
Set :ref:`Keep drift <set-drift_s>` to a number of seconds: speed changes slower than that are
kept, and only the faster wow and flutter is corrected.

.. figure:: /img/keep_drift.png
   :alt: The correction with Keep drift at 5 s

   *Keep drift* at 5 s: the orange curve wobbles around zero and leaves the slow part of the white
   one alone.

Long files
----------

deflutter handles 30-minute transfers at 192 kHz. A few things are worth knowing.

Memory
    The file is held in memory, and a second copy once a preview is rendered. Thirty minutes of
    192 kHz stereo peak at about 7 GB; ten minutes at about 3.5 GB.

Time
    On a laptop, ten minutes of 192 kHz stereo take about 2 s to open, 9 s to find the tones, 45 s
    to correct and 18 s to export. Long operations show their progress in the status bar and can be
    cancelled.

The time step of the measurement
    To bound memory, the measurement of a very long selection is made in coarser time steps, and
    the status bar says so: *Hop raised to … for this length: narrow the band for finer time
    resolution*. Do as it says: set :ref:`Band min <set-fmin>` and :ref:`Band max <set-fmax>`
    closely around your reference tone and press :guilabel:`Find tones` again. Less spectrum to
    keep means finer steps.

Tune on a part, then do it all
    Select a minute, press :guilabel:`Correct`, listen, adjust the settings. Then deselect
    (:kbd:`Ctrl+D`), press :guilabel:`Find tones` to search the whole file, and :guilabel:`Correct`.
    The settings stay.

The cache
    Measurements and previews are kept in a cache folder so that reopening a project is quick. On
    long files it grows to several gigabytes; it is safe to delete
    (:doc:`/manual/projects`).
