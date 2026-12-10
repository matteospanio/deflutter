Your first correction
=====================

One button
----------

Press :guilabel:`Correct` (:kbd:`Ctrl+R`).

.. figure:: /img/correct.gif
   :alt: Pressing Correct: the tones are found, then the preview is rendered

   Pressing **Correct**.

deflutter does three things, one after the other, and fills the panel as it goes:

1. it **finds the reference tones** and follows them through the recording. They appear in the
   table of section 1, and as coloured lines over the spectrogram;
2. it **decides what to correct**: only the accidents, if the tape is steady between them, or the
   whole recording if it wobbles all the time, as this one does. The choice appears in the table of
   section 2;
3. it **renders a preview** of the corrected audio.

Nothing has been written to disk yet: the preview is there for you to judge.

Reading the result
------------------

.. figure:: /img/result.png
   :alt: The result line under the Correct button

   The result, under the button.

The line under the button reports how well the correction worked. deflutter follows the same tones
again in the corrected audio and compares:

    Corrected 1 stretch, 40.0 s. Speed error there: 9.48 → **0.07 cents RMS** (−42.9 dB). Length
    unchanged.

The speed error is given in **cents**, as a pitch error: 100 cents are one semitone, and 17 cents
are about 1 % of speed. *RMS* is the average size of the error over the corrected stretches. Before
the correction the tones strayed by 9.5 cents on average; after it, by 0.07 cents, a hundredth of
what the ear can notice. A figure well under one cent means the wobble is gone.

*Length unchanged* means that the corrected file has exactly as many samples as the original, and
that everything in it still happens at the same instant. :doc:`timing` explains when you may want
otherwise.

The same story is told by the deviation plot:

.. figure:: /img/deviation.png
   :alt: The deviation plot: orange before, green after

   The speed error before (orange) and after (green).

The orange curve is the speed error that was measured and is being removed. The green one is the
error left in the result: a good correction is a green line lying flat on zero.

Listening
---------

Press :kbd:`Space` to play, and again to stop. :kbd:`Shift+B` switches between the original and the
corrected audio while it plays; the spectrogram switches with it, so you see what you hear.

.. figure:: /img/ab.gif
   :alt: Switching between the original and the corrected spectrogram

   **Corrected** (Shift+B) switches the picture and the sound together. In the corrected
   spectrogram the two tones are straight; the tone in between, which was added after the
   recording, now carries the wobble instead. More about that in :doc:`steps`.

Exporting
---------

When you are satisfied, press :guilabel:`Export…` (:kbd:`Ctrl+E`) and choose a file name. That is
the whole job: three clicks.

Working on a part of the recording
----------------------------------

If only a part of the recording needs correcting, drag over it on either plot *before* pressing
:guilabel:`Correct`. The line under the button then says *Working on the selection …*, and
everything stays inside it: the search for the tones, the choice of what to correct, the correction.
Outside it, the corrected file is identical to the original, sample for sample.

Correct never undoes your work
------------------------------

You can press :guilabel:`Correct` at any moment. It only fills in what is missing: the tones if
none were searched for, the stretches if none were chosen, and then the preview. Anything you did
yourself, in the ways the next chapters describe, is kept as it is.
