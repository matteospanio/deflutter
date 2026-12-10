Correcting by hand
==================

There are three ways to work with deflutter, and they mix freely:

1. **automatic**: press :guilabel:`Correct` (:doc:`one-click`);
2. **automatic, step by step**: inspect and adjust what each step found (:doc:`steps`);
3. **by hand**: decide yourself where the tone runs. This chapter.

By hand you can repair a stretch where the automatic tracking went wrong, reshape the correction
curve as you see fit, or correct a recording whose tone deflutter cannot follow at all.

The tools are in the toolbar, and the actions on a selection in the bar under it:

.. figure:: /img/toolbar.png
   :alt: The toolbar

.. figure:: /img/selbar.png
   :alt: The selection bar

Everything in this chapter can be undone with :kbd:`Ctrl+Z` and redone with :kbd:`Ctrl+Y`.

Guides
------

As with the rulers of an image editor, **drag from an axis into the plot** to pull out a guide
line: from the frequency ruler for a frequency, from the time axis for an instant, from the cents
axis of the deviation plot for a deviation.

.. figure:: /img/guide_pull.gif
   :alt: Pulling a frequency guide out of the ruler

   A guide pulled from the frequency ruler and dropped where the tone rests. The status bar then
   gives the distance of the mouse from the guide in cents.

A frequency guide laid where a tone should be shows at a glance how far it strays. With a guide on
the plot, the status bar adds the distance from the nearest one:

.. figure:: /img/guide_readout.png
   :alt: The status bar with the distance from a guide

- Drag a guide to move it; drag it off the plot to delete it.
  :menuselection:`View --> Remove all guides` removes them all.
- Right-click a frequency guide to make it the nominal frequency (f0) of the nearest reference
  tone:

  .. figure:: /img/guide_menu.png
     :alt: The menu of a frequency guide

- With :guilabel:`Snap` on, selections, the edges of the stretches and the pencil stick to the
  guides when they come within a few pixels.

Guides are saved with the project.

The grid
--------

.. figure:: /img/grid_menu.png
   :alt: The Grid menu

   The **Grid** menu.

The :guilabel:`Grid` menu shows or hides the grid and sets the distance between its lines, on each
axis: seconds, hertz on the spectrogram, cents on the deviation plot. Left on *auto*, the lines
follow the zoom. :guilabel:`Snap to grid lines too` makes the grid lines attract what the guides
attract.

.. figure:: /img/grid_fixed.png
   :alt: A grid with fixed steps of 2 s, 100 Hz and 5 cents

   A grid of 2 s, 100 Hz and 5 cents, zoomed on the 15 625 Hz tone.

The pencil
----------

Take the **Pencil** (:kbd:`P`) and draw on either plot.

.. important::

   The pencil traces **where the tone runs**, not where you would like it to be. What you trace
   takes the place of the measured curve, and :guilabel:`Correct` straightens it onto the dashed
   line like any other. On the deviation plot this means: draw the error, and it gets removed.

.. figure:: /img/pencil_dev.gif
   :alt: Drawing freehand on the deviation plot

   Freehand on the deviation plot. Here the bump is traced at about half its height: only that
   half will be corrected.

What you draw appears in **yellow**, with a dot at every point. Where there is a yellow line, the
correction (orange) follows it instead of the measured curve (white). A new stroke replaces
whatever was drawn under it.

**Quantize.** A hand trembles. With :guilabel:`Quantize` on, a stroke is turned into points one
step apart, each the average of your hand around it, joined by straight lines. The step follows the
zoom, so zooming in lets you draw finer; if you gave the grid a time step, the pencil puts one
point on every grid line. The status bar shows the step, and how many cents one pixel is worth:

.. figure:: /img/pencil_readout.png
   :alt: The status bar while drawing

**Straight segments.** Click to set a point, then :kbd:`Shift`\ +click somewhere else: a straight
line joins the two. Go on with :kbd:`Shift`\ +click to draw a broken line.

.. figure:: /img/shift_click.gif
   :alt: Straight segments with Shift+click

   Click, then Shift+click three times.

**Drawing well.** Zoom in first. A wobble of 1 % is a hair's breadth on the full frequency scale,
and the pencil gets finer as you zoom, on both axes. With the pencil in hand the guides do not move
when you draw across them, and the pencil sticks to them if :guilabel:`Snap` is on: a cents guide
makes a perfect ruler for a flat stretch.

Retouching a selection
----------------------

Often the automatic curve is right except in one spot. Here an interference next to the two tones
pulled the tracking away for a quarter of a second, at 17 s: the curve shows a step that is not a
speed change.

.. figure:: /img/glitch.png
   :alt: A step in the correction curve where the tracking was disturbed

   The small step at 17 s is a tracking error, not a speed error.

Select the stretch around it with the Select tool (:kbd:`T`) and use the selection bar:

.. figure:: /img/retouch.gif
   :alt: Selecting the step, Interpolate, Smooth, then Correct

   Select, **Interpolate**, **Smooth** twice, then **Correct**.

.. include:: /_gen/actions.inc

The first two leave a yellow line, like the pencil. Remember that :guilabel:`No correction` takes
the selection out of the stretches, so :guilabel:`Reset to automatic` does not bring it back:
:kbd:`Ctrl+Z` does, or :guilabel:`Add selection`.

.. figure:: /img/retouched.png
   :alt: The curve after the retouch

   After the retouch. The result line now ends with *outside what was drawn by hand*: where you
   overruled the measurement, deflutter does not measure the result against it.

By hand and nothing else
------------------------

If deflutter cannot find your tone, or you would rather decide everything yourself, do not press
:guilabel:`Find tones`. Zoom on the tone and trace it on the spectrogram:

.. figure:: /img/pencil_spec.gif
   :alt: Tracing a tone on the spectrogram with the pencil

   Tracing the 15 625 Hz tone on the spectrogram, with no tones searched for.

The tone appears in the table with the type *by hand*. Its nominal frequency (f0) starts where your
stroke rests most of the time. If you know the true value, type it in the *f0* column, or lay a
frequency guide there, right-click it and choose *Use as nominal frequency*: the yellow line stays
on the tone, and the deviation is measured from the new value.

Now press :guilabel:`Correct`. In manual work nothing is decided for you: deflutter searches for no
tones and corrects exactly what you drew, and only where you drew it.

.. figure:: /img/by_hand.png
   :alt: The result of a correction by hand alone

   The stretch covers what was drawn, 7.15 to 13.85 s, and its check says *by hand*.

With no tracked tone, the result cannot be measured: the line under the button says *No tracked
tone to measure the result with: compare the spectrograms and listen*. So do that: press
:kbd:`Shift+B`.

.. figure:: /img/by_hand_corrected.png
   :alt: The corrected spectrogram: the traced stretch is straight

   The corrected spectrogram. The tone is straight where it was traced, and untouched elsewhere.

If you then press :guilabel:`Find tones`, a tone found where you drew takes the place of the one
*by hand* and keeps its f0; what you drew stays.

Without the deviation plot
--------------------------

The :guilabel:`Deviation pane` switch hides the lower plot. The curve is then edited over the
spectrogram alone, which gets all the room.

.. figure:: /img/no_dev.png
   :alt: The window with the deviation plot hidden

   The deviation plot hidden.

.. note::

   The pencil draws on the stretch of the recording the tones were found on (the whole file, if
   you never pressed :guilabel:`Find tones`). To draw outside it, select what you need and press
   :guilabel:`Find tones` again, or draw before searching.
