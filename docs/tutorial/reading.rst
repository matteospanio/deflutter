Reading the picture and moving around
=====================================

Before changing anything by hand, learn to read what the two plots show and to move around in them.

The spectrogram
---------------

.. figure:: /img/corrected.png
   :alt: The window after a correction

   After **Correct**.

The spectrogram shows the recording itself: time from left to right, frequency from bottom to top,
loud sounds bright.

- Each **coloured line** follows a reference tone, as deflutter tracked it. Its colour is that of
  its row in the table of section 1.
- The **dashed line** of the same colour is where that tone should be: its *nominal frequency*,
  called **f0**. The distance between the two lines is the speed error.
- The stretches that get corrected are **shaded orange**.

The deviation plot
------------------

.. figure:: /img/deviation.png
   :alt: The deviation plot

The deviation plot shows the speed error alone, in cents, against the same time axis. Zero is the
right speed; above zero the tape ran fast and everything sounds sharp.

.. list-table::
   :widths: 18 82

   * - White
     - The speed error **measured** on the reference tones (all of them together).
   * - Orange
     - The **correction**: what will be removed. It follows the white curve, a little smoother, and
       exists only inside the stretches that get corrected.
   * - Yellow
     - What you **drew by hand** (:doc:`by-hand`).
   * - Green
     - What is **left** after the correction, measured on the corrected audio.
   * - Dashed
     - The two levels deflutter uses to tell an accident from the normal jitter of the tape
       (:doc:`steps`).
   * - Thin, coloured
     - Each reference tone on its own.

Moving around
-------------

.. figure:: /img/navigate.gif
   :alt: Selecting a time range, zooming into it, zooming out

   Select a time range, zoom into it, zoom out full.

Selecting
    With the **Select** tool (:kbd:`T`, the one active when you open a file) drag on either plot
    to select a time range; drag its edges to adjust it. The selection limits what
    :guilabel:`Correct`, :guilabel:`Find tones` and the selection bar act on, and what
    :kbd:`Space` plays. :kbd:`Ctrl+A` selects everything, :kbd:`Ctrl+D` or :kbd:`Esc` deselects.

Zooming
    Turn the mouse wheel over a plot. Over an axis, the wheel zooms that axis only: over the
    frequency axis to spread a tone out, over the time axis to stretch time. :kbd:`Ctrl+=` and
    :kbd:`Ctrl+-` zoom in time, :kbd:`Ctrl+Shift+Up` and :kbd:`Ctrl+Shift+Down` in frequency.
    :kbd:`Ctrl+\\` zooms to the selection and :kbd:`Ctrl+0` zooms out full; both are also buttons.
    With the **Zoom** tool (:kbd:`Z`), drag a rectangle to zoom into it; a click zooms in,
    :kbd:`Alt`\ +click zooms out.

Panning
    Drag with the middle button, or take the **Grab** tool (:kbd:`G`) and drag.

The two plots always show the same stretch of time. The cents of the deviation plot fit what is in
view: zoom in on a quiet stretch and small errors fill the plot.

The frequency scale
-------------------

.. figure:: /img/scale.png
   :alt: The menu of the frequency ruler

   Right-click the frequency ruler.

Right-click the frequency ruler to choose the scale: *mel* (the default) shows the music and a high
pilot tone together, *log* gives more room to the low notes, *linear* suits a pilot tone high above
the programme. If weak tones do not show, raise :ref:`Contrast <set-dyn_range>` in the Advanced
settings.

The status bar
--------------

.. figure:: /img/status.png
   :alt: The status bar

The status bar shows what is under the mouse: the time, and the frequency and level over the
spectrogram or the deviation in cents over the deviation plot. Messages appear here too, in amber,
and so does the progress of long operations, with a :guilabel:`Cancel` button.

The keys are those of iZotope RX wherever RX has the same command. :doc:`/manual/shortcuts` lists
them all.
