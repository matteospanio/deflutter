The window
==========

.. figure:: /img/window.png
   :alt: The window, its parts numbered

   1 Correct · 2 Reference tone · 3 What to correct · 4 Listen and export · 5 toolbar ·
   6 selection bar · 7 spectrogram · 8 deviation plot · 9 status bar.

The panel
---------

.. figure:: /img/panel.png
   :alt: The panel
   :figwidth: 45%
   :align: right

   The panel.

Correct
^^^^^^^

:guilabel:`Correct` (:kbd:`Ctrl+R`) renders the corrected preview, after doing whatever is still
missing: finding the tones if none were searched for, choosing the stretches if there are none. It
never replaces what is already there.

- With something drawn by hand and no tones searched for, it searches for none and corrects the
  drawing alone.
- It chooses the anomalies only, unless they would leave more than one cent RMS of speed error
  outside them: then the whole selection.

:guilabel:`Guide` (:kbd:`F1`) opens the quick guide, docked in the window.

Under the button, the first line says what deflutter is working on (the whole file or the
selection), the second reports the last preview: the number of stretches and their total length,
the speed error in them before and after, in cents RMS, with the reduction in dB, and whether the
length of the file changed.

1 · Reference tone
^^^^^^^^^^^^^^^^^^

:guilabel:`Find tones`
    Searches the selection (the whole file if there is none; at least half a second) for steady
    tones and follows them. It replaces the tones and the stretches found before; what was drawn by
    hand stays.

The table
    .. list-table::
       :widths: 18 82

       * - On
         - The tone takes part in the measurement. With several ticked, their median is used.
       * - f0 (Hz)
         - Nominal frequency. Editable.
       * - Search ±%
         - How far from its starting frequency the tone may be followed. Editable.
       * - Type
         - *moving*, *fixed* or *by hand*.
       * - Conf
         - Median confidence in dB: the level of the tone over the noise of its band.
       * - Peak
         - Largest deviation in cents.

:guilabel:`Re-estimate f0`
    Computes the nominal frequency of the selected rows again (of all rows if none is selected).

:guilabel:`Remove`
    Removes the selected rows.

2 · What to correct
^^^^^^^^^^^^^^^^^^^

:guilabel:`Whole selection`
    One stretch over the selection, or over everything the tones cover: the speed curve is
    flattened all along it, without thresholds.

:guilabel:`Only anomalies`
    Finds the stretches where the speed leaves its normal range, checks each one, and switches on
    those that pass.

:guilabel:`Add selection`
    Adds the selected time range as a stretch.

The table
    .. list-table::
       :widths: 18 82

       * - On
         - The stretch is corrected.
       * - Timing
         - Its timing is corrected with its pitch.
       * - Start, End
         - In seconds. Editable; the edges can also be dragged on the plots.
       * - Peak
         - Largest correction in cents.
       * - Check
         - *coherent*, *unverified*, *incoherent* or *by hand*; the tooltip gives the details.
       * - Intensity
         - Fraction of the correction applied. Editable.

    Double-click the *Peak* or *Check* cell to zoom on the stretch.

:guilabel:`Enable all`
    Switches every stretch on, whatever its check.

:guilabel:`Delete`
    Deletes the selected rows.

:guilabel:`Correct timing too`
    See :ref:`the setting <set-timing>`.

3 · Listen and export
^^^^^^^^^^^^^^^^^^^^^

:guilabel:`Play / Stop` (:kbd:`Space`)
    Plays the selection, else what is in view.

:guilabel:`Listen`
    *Original*, *Corrected* or *Difference* (original minus corrected; not with timing corrected).

:guilabel:`Spectrogram`
    *Original* or *Corrected*.

:guilabel:`Loop selection` (:kbd:`Ctrl+L`)
    Repeats what is played.

:guilabel:`Bit depth` and :guilabel:`Export…` (:kbd:`Ctrl+E`)
    Write the corrected preview to a WAV or FLAC file.

Advanced settings
^^^^^^^^^^^^^^^^^

Every setting, in five groups, and :guilabel:`Reset to automatic`. See :doc:`settings`.

The toolbars
------------

.. figure:: /img/toolbar.png
   :alt: The toolbar

   The toolbar.

From the left: the four tools (:doc:`tools`); undo and redo; the :guilabel:`Grid` menu; the
switches :guilabel:`Snap`, :guilabel:`Quantize` and :guilabel:`Deviation pane`;
:guilabel:`Corrected` (:kbd:`Shift+B`), which shows the corrected spectrogram and plays the
corrected preview; zoom out full (:kbd:`Ctrl+0`). A switch that is on is orange.

.. figure:: /img/selbar.png
   :alt: The selection bar

   The selection bar.

The selection bar shows the selected time range and what can be done to it: the four actions on the
curve (:doc:`tools`) and :guilabel:`Zoom to selection` (:kbd:`Ctrl+\\`).

The plots
---------

.. figure:: /img/plots.png
   :alt: The spectrogram and the deviation plot

   The spectrogram and the deviation plot.

Spectrogram
    The original recording, or the corrected preview. Over it: each reference tone as tracked
    (coloured line) and its nominal frequency (dashed, same colour); what was drawn by hand
    (yellow, over every ticked tone); the stretches (orange shading with draggable edges, pale when
    switched off); the selection (blue); the guides (dashed, labelled); the playback line (white).

Deviation plot
    The speed error in cents over the same time axis: measured (white), correction (orange), drawn
    by hand (yellow), left after correction (green), each tone on its own (thin, its colour), the
    trigger and release levels (dashed). It can be hidden.

The rulers
    Drag from a ruler into its plot to pull out a guide. Right-click the frequency ruler for the
    scale. The wheel over a ruler zooms that axis.

The status bar
--------------

.. figure:: /img/status.png
   :alt: The status bar

On the left, what is under the mouse: time; frequency and level over the spectrogram; deviation
over the deviation plot; the distance from the nearest guide; with the pencil, its step and the
cents in one pixel. Messages appear in amber. On the right, the progress of the operation under way
and :guilabel:`Cancel`.

The menus
---------

.. figure:: /img/menus.png
   :alt: The five menus

   The menus, with their keys.

The quick guide
---------------

.. figure:: /img/quick_guide.png
   :alt: The quick guide docked on the right of the window

   **F1** docks a short guide in the window: how to work, and what every setting does.

The start page
--------------

.. figure:: /img/start.png
   :alt: The start page

Shown when no project is open, and by :menuselection:`File --> Recent projects`
(:kbd:`Ctrl+Shift+O`). Double-click a project to open it; :guilabel:`Remove from list` forgets a
project without touching its audio file.
