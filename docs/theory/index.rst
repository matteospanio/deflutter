How the correction works
========================

This part describes the signal processing of deflutter, step by step and with its formulas. It is
meant for readers who want to know what the buttons compute: none of it is needed to use the app.

The processing is a chain of five steps, each feeding the next:

.. list-table::
   :header-rows: 1
   :widths: 6 30 64

   * -
     - Step
     - Result
   * - 1
     - :doc:`Measuring <measuring>`
     - The speed error :math:`e(t)`, from the reference tones or from what was drawn by hand.
   * - 2
     - :doc:`Deciding <deciding>`
     - The stretches to correct, each checked, and the speed ratio :math:`r(t)` to remove.
   * - 3
     - :doc:`Correcting the pitch <pitch>`
     - The recording with every frequency divided by :math:`r(t)`, the same length as before.
   * - 4
     - :doc:`Correcting the timing <timing>`
     - Where asked for, the stretch replayed at the right speed instead.
   * - 5
     - :doc:`Checking <results>`
     - The speed error measured again on the result.

Everything is deterministic: the same file and settings give the same samples.

.. toctree::
   :maxdepth: 2

   model
   measuring
   deciding
   pitch
   timing
   results
