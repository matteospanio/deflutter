Settings
========

Every setting of deflutter, with the values it can take and the one it has when you do not touch
it. They are in the :guilabel:`Advanced settings` box of the panel, except the last three groups,
which sit where they are used.

.. figure:: /img/advanced.png
   :alt: The Advanced settings box
   :figwidth: 42%
   :align: right

   The Advanced settings.

You rarely need them. The settings of the measurement are chosen from the sample rate when a file
is opened; the levels that find the anomalies adapt to how noisy the speed curve is; the smoothing
is automatic. :guilabel:`Reset to automatic`, at the bottom of the box, brings all of that back for
the open file.

The settings of *Finding anomalies* and *Correction curve* act at once: change one and watch the
deviation plot. Those of *Finding the tone* act at the next :guilabel:`Find tones`; those of *Pitch
correction* at the next :guilabel:`Correct`.

Settings are saved with each project.

Display
-------

How the spectrogram is drawn. Nothing here changes the audio.

.. include:: /_gen/display.inc

Finding the tone
----------------

How the recording is measured when you press :guilabel:`Find tones`
(:doc:`/theory/measuring`).

.. include:: /_gen/finding-the-tone.inc

Finding anomalies
-----------------

How :guilabel:`Only anomalies` tells an accident from the normal jitter of the tape, and how it
checks it (:doc:`/theory/deciding`). σ is the normal jitter of the speed curve, measured on the
curve itself.

.. include:: /_gen/finding-anomalies.inc

Correction curve
----------------

How the measured curve becomes the correction (orange).

.. include:: /_gen/correction-curve.inc

Pitch correction
----------------

The phase vocoder that corrects the pitch without changing the length
(:doc:`/theory/pitch`). These settings do not apply to the stretches whose timing is corrected.

.. include:: /_gen/pitch-correction.inc

What to correct
---------------

Under the table of the stretches.

.. include:: /_gen/what-to-correct.inc

Export
------

Next to the :guilabel:`Export…` button.

.. include:: /_gen/export.inc

Toolbar
-------

The :guilabel:`Grid` menu and the switches of the toolbar.

.. include:: /_gen/toolbar.inc

In the tables
-------------

Three values are set per row, in the tables of the panel (:doc:`window`):

Search ±% (references)
    How far from its starting frequency a tone may be followed. 15 % when untouched.

f0 (references)
    The nominal frequency of a tone.

Intensity (stretches)
    The fraction of the correction applied to a stretch. 1 when untouched.
