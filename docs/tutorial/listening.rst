Listening and exporting
=======================

.. figure:: /img/listen.png
   :alt: Section 3 of the panel

   Section 3: listen and export.

Listening
---------

:kbd:`Space` plays and stops. It plays the selection if there is one, otherwise what is in view,
and a white line follows the sound across both plots.

:guilabel:`Listen` chooses what is played:

Original
    The recording as it is.

Corrected
    The preview. If none was rendered yet, the original is played and the status bar says so.

Difference
    Original minus corrected: what the correction changed. Silence outside the corrected stretches
    proves that nothing else was touched. It is not available when the timing is corrected too,
    since original and corrected no longer line up.

:guilabel:`Spectrogram` chooses which of the two is drawn. :kbd:`Shift+B`, or the
:guilabel:`Corrected` button of the toolbar, switches both at once between original and corrected.

Tick :guilabel:`Loop selection` (:kbd:`Ctrl+L`) to repeat the selection: the quickest way to
compare a passage before and after, switching with :kbd:`Shift+B` while it loops.

What to listen for
------------------

- **Sustained notes**: piano, organ, held strings. Wow is most audible there, and so is its
  absence.
- **Attacks**: plucks and drums should stay as sharp as in the original. If they smear, see
  :ref:`Keep attacks sharp <set-transient>` and the :ref:`slice length <set-pv_fft>` of the pitch
  correction.
- **The edges of the stretches**: nothing should be heard where a correction comes in or goes out.

Exporting
---------

Choose the :ref:`Bit depth <set-bit_depth>` and press :guilabel:`Export…` (:kbd:`Ctrl+E`). The
export writes the corrected preview, the whole file, as WAV or FLAC according to the extension you
give. The sample rate and the channels are those of the original.

- *24* suits archival masters; *32f* (floating point, WAV only) cannot clip.
- A correction can raise a peak slightly. If samples had to be clipped at 16 or 24 bit, the status
  bar says how many: export again at *32f*, or lower the level of the source first.
- deflutter reopens the file it wrote and checks its length, sample rate and channels.

The original file is never modified.

Coming back later
-----------------

A project is saved at every step: its tones, its stretches, what you drew, its settings and its
guides. Reopen it from :menuselection:`File --> Recent projects` (:kbd:`Ctrl+Shift+O`) or from the
start page: the last preview comes back with it, from a cache, without being rendered again. If the
audio file was moved, deflutter asks where it is.
