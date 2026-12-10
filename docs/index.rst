deflutter
=========

**deflutter** corrects wow, flutter and speed anomalies in audio transfers of tapes and discs. It
follows a tone that was recorded together with the programme (a pilot tone, bias leakage, the line
whistle of a television set, mains hum), measures how the speed of the carrier bent it, and un-bends
the whole recording by the same amount.

Everything runs on your computer and is deterministic: no machine learning, no cloud.

.. figure:: /img/corrected.png
   :alt: The deflutter window after a correction

   One click on **Correct**: the two wobbly tones at the top of the spectrogram are the reference,
   the orange curve is the speed error that was measured and removed, the green one is what is left.

How this documentation is organised
-----------------------------------

:doc:`The tutorial <tutorial/index>`
    Nine short chapters to read in order, each building on the one before: from the first
    correction with one button to drawing the speed curve by hand. Every step is shown on the
    window.

:doc:`The manual <manual/index>`
    The reference, to look things up in: every area of the window, every tool, every setting, every
    key.

:doc:`How the correction works <theory/index>`
    The signal processing behind the buttons, with its formulas: how the speed is measured, how the
    pitch is corrected without changing the length, how the timing is corrected by varispeed.

.. toctree::
   :hidden:
   :maxdepth: 2
   :caption: Tutorial

   tutorial/index

.. toctree::
   :hidden:
   :maxdepth: 2
   :caption: Manual

   manual/index

.. toctree::
   :hidden:
   :maxdepth: 2
   :caption: How it works

   theory/index

deflutter is free software, released under the GNU General Public License, version 3 or later. The
source code is on `GitHub <https://github.com/matteospanio/deflutter>`_.
