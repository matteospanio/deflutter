Tutorial
========

Read these chapters in order: each one uses what the one before explained. The first three are all
you need for most recordings; the others open up every step of the correction, down to drawing the
speed curve by hand.

.. toctree::
   :maxdepth: 1
   :numbered:

   start
   one-click
   reading
   steps
   listening
   by-hand
   timing
   long-tapes
   troubleshooting

.. admonition:: The recordings in the pictures

   The screenshots and animations show the real window working on synthetic recordings: a tune with
   two tones recorded along with it, at 15 625 Hz (the line whistle of a television set) and at
   19 kHz (the pilot of FM stereo), and a third tone at 17.5 kHz added later, by the transfer.
   The first recording, *tape*, wobbles all the time and has two accidents; the second, *steady*,
   runs at the right speed apart from three accidents. With a checkout of the source code you can
   write them to the ``demo`` folder and follow along::

       uv run --group docs python docs/media.py tapes

   Any recording of your own that carries a steady tone works just as well.
