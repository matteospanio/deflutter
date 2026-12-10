Glossary
========

.. glossary::
   :sorted:

   wow
       Slow variations of the speed of a tape or disc, up to a few per second: heard as a wavering
       pitch.

   flutter
       Faster variations of speed, from a few to hundreds per second: heard as a roughness or a
       gargling.

   reference tone
       A steady tone recorded together with the programme, on the same carrier: a pilot tone, bias
       leakage, the line whistle of a television set, mains hum. Whatever the speed did to the
       programme, it did to this tone.

   nominal frequency
   f0
       The frequency a reference tone has when the speed is right. The speed error is measured
       against it.

   deviation
   speed error
       How far the speed is from the right one: the observed frequency of a reference tone divided
       by its nominal frequency, minus one. Shown in cents.

   cent
       A hundredth of a semitone. A deviation of 1 % is about 17 cents; one cent is 0.058 %.

   RMS
       Root mean square: the average size of a quantity that swings around zero. deflutter reports
       the speed error in cents RMS.

   moving tone
       A tone that shows real excursions: it went through the faulty transport and carries the
       speed error.

   fixed tone
       A tone that never moves in a recording whose other tones do: it was added after the
       recording, and says nothing about the speed.

   stretch
       A time range of the recording that gets corrected, with its fades, its intensity and its
       timing flag. A row of the *What to correct* table.

   anomaly
       A stretch where the speed clearly leaves its normal range, found by
       :guilabel:`Only anomalies`.

   coherent
       Said of a stretch where two or more reference tones follow the same deviation curve: the
       mark of a true speed error.

   correction curve
   profile
       The deviation that is removed over a stretch: the measured curve, smoothed and faded in and
       out at the edges. The orange curve.

   residual
       The speed error left after the correction, measured on the corrected audio. The green
       curve.

   phase vocoder
       The processing that changes the pitch of a sound without changing its duration, by working
       on short overlapping slices of its spectrum. deflutter uses it to correct the pitch alone.

   varispeed
       Playing a recording at a varying speed. deflutter uses it, by resampling, to correct pitch
       and timing together.

   guide
       A line pulled out of a ruler and left on a plot, to measure and to draw against.

   selection
       The time range chosen by dragging on a plot. It limits what the commands act on.

   preview
       The corrected audio, rendered in memory by :guilabel:`Correct`. Exporting writes it to a
       file.
