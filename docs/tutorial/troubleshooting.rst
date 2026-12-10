When things go wrong
====================

Finding the tone
----------------

*No moving reference tone found.*
    The selection may lie entirely inside a speed error, so that no tone ever rests: widen it to
    include steady audio. The tone may be too weak to stand out: lower
    :ref:`Min prominence <set-prominence>`, raise :ref:`Contrast <set-dyn_range>` to see it,
    double-click it on the spectrogram, or trace it with the pencil (:doc:`by-hand`).

The table lists notes of the music.
    A long, steady note (an organ pedal, an electronic drone) looks like a reference tone. Untick
    or remove it. Raising :ref:`Band min <set-fmin>` above the music keeps the search among the
    pilot tones.

A line jumps onto a neighbouring tone.
    Lower *Search ±%* in its row, or choose the *blackmanharris*
    :ref:`window <set-window>`, which separates a weak tone from a loud neighbour better.

The line is broken or noisy.
    The tone is weak. A longer :ref:`slice <set-n_fft>` finds weaker tones, at the price of
    blurring fast flutter. Or trace the tone by hand where the tracking fails.

*The tones were found on … only: press Find tones to update.*
    The tones were searched on a selection and you are now working outside it. Press
    :guilabel:`Find tones`.

Choosing what to correct
------------------------

The tone wobbles everywhere, yet few or no anomalies are found.
    That is continuous wow: use :guilabel:`Whole selection` (:doc:`long-tapes`).

*Nothing to correct: the speed error is only … cents RMS.*
    The tones are steady to within a cent. If you hear a problem, it is not a speed error of the
    carrier, or the reference tones were added after the recording.

*Nothing is switched on in the What to correct table.*
    Every stretch failed its check and was left off. Read the *Check* column (:doc:`steps`): if a
    *fixed* tone contradicts the only moving one, decide which of them really went through the
    tape, untick the other, or switch the stretches on yourself.

Everything is *incoherent*.
    A tone that does not belong to the tape is ticked: untick it. If the tones of the tape
    themselves disagree, the cause is not a speed error, and a correction of the whole recording
    would do harm.

An anomaly is cut short, or two should be one.
    Lower :ref:`Release <set-k_off>` to include the slow tails; raise
    :ref:`Gap fill <set-gap_ms>` to merge neighbours; or drag the edges of the stretch.

The result
----------

The green curve is not flat.
    Look at where it rises. At the edges of the stretches: widen them, or use
    :guilabel:`Whole selection`. Everywhere, as a fast ripple: the flutter is faster than the
    measurement can follow, so use a shorter :ref:`slice <set-n_fft>` and a smaller
    :ref:`step <set-hop>`, and check that :ref:`Smoothing <set-smooth_ms>` is on *auto*.

The correction sounds phasey or hollow.
    Use a longer :ref:`slice <set-pv_fft>` for the pitch correction, or an
    :ref:`overlap <set-pv_overlap>` of 16. For a stretch whose length may change, correcting the
    :doc:`timing too <timing>` avoids this processing altogether.

Attacks are smeared.
    Keep :ref:`Keep attacks sharp <set-transient>` on, and try a shorter
    :ref:`slice <set-pv_fft>`.

The pitch is right but the whole recording is slightly sharp or flat.
    The nominal frequency is off: with no steady stretch, deflutter takes the median speed as the
    right one. Type the true frequency of the tone in the *f0* column.

Working
-------

The pencil does not draw.
    It draws on the stretch the tones were found on; the status bar says which. Select what you
    need and press :guilabel:`Find tones` again.

:kbd:`Space` does not play.
    Make sure the system has an audio output. The status bar says *No preview rendered yet:
    playing the original* when :guilabel:`Corrected` is chosen before any correction.

Long files are slow or run out of memory.
    See :doc:`long-tapes`.

Settings were changed and things got worse.
    :guilabel:`Reset to automatic`, at the bottom of the Advanced settings, restores the values
    deflutter chose for this file.
