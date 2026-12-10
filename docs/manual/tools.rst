Tools, actions, guides and grid
===============================

The tools
---------

.. figure:: /img/toolbar.png
   :alt: The toolbar

One tool is active at a time; it decides what the left mouse button does on the plots. The keys are
those of iZotope RX.

.. include:: /_gen/tools.inc

:kbd:`Esc` deselects and goes back to the Select tool. Whatever the tool, the wheel zooms, the
right button dragged zooms, and the middle button dragged pans.

With the Select tool, a double click on the spectrogram follows the tone under the mouse and adds
it to the references (after :guilabel:`Find tones`).

The pencil in detail
^^^^^^^^^^^^^^^^^^^^

- It traces the signal: what is drawn replaces the measured curve, and the correction straightens
  it. Drawn on the spectrogram, a stroke is read against the nominal frequency of the nearest
  reference tone and stays with it: if that f0 changes, the line stays on the tone. Away from every
  reference, it creates one of type *by hand*, whose f0 starts at the median of the stroke.
- Pieces never overlap: a new stroke replaces what it covers.
- Whatever is drawn is corrected: if it lies outside the stretches, the stretch it touches is
  widened, or it gets one of its own.
- **Quantize** on: one point per step, the average of the stroke around it. The step is the
  :ref:`time step of the grid <set-grid_t>` if one is set; otherwise the round number (1, 2 or 5
  times a power of ten) that fits in 10 pixels. It is never finer than the time step of the
  measurement.
- **Quantize** off: one point per pixel, or per time step of the measurement where that is coarser.
- :kbd:`Shift`\ +click draws a straight segment from the last point.
- It draws on the time range the tones were found on.

The actions on a selection
--------------------------

.. figure:: /img/selbar.png
   :alt: The selection bar

Select a time range, then press an action. They are also in the :menuselection:`Edit` menu.

.. include:: /_gen/actions.inc

Notes:

- *Interpolate* and *Smooth* leave a piece drawn by hand (yellow) over the selection.
- *Smooth* is a Gaussian of 0.15 s; each press smooths what the one before left.
- *No correction* removes the selection from the stretches, splitting those it crosses. The audio
  there is really untouched. *Reset to automatic* does not bring it back; undo or
  :guilabel:`Add selection` do.
- *Reset to automatic* removes what was drawn inside the selection; the measured curve applies
  again.

Guides
------

- **Create**: drag from a ruler into its plot. Frequency guides from the frequency ruler, time
  guides from either time axis (they cross both plots), cents guides from the ruler of the
  deviation plot.
- **Move**: drag (not with the pencil, which draws along them). **Delete**: drag off the plot, or
  right-click, :guilabel:`Remove guide`. :menuselection:`View --> Remove all guides`.
- **Use as nominal frequency**: right-click a frequency guide. The nearest reference tone takes its
  frequency as f0.
- The status bar shows the distance of the mouse from the nearest guide, in cents for a frequency.
- Guides are saved with the project.

Grid and snap
-------------

.. figure:: /img/grid_menu.png
   :alt: The Grid menu

The grid is drawn on both plots. Each axis has its own step, *auto* by default
(:ref:`settings <set-grid>`). A fixed step whose lines would be closer than 4 pixels falls back to
automatic ticks until you zoom in.

With :guilabel:`Snap` on, selections, the edges of the stretches and the points of the pencil move
onto a guide that is within 8 pixels; with :guilabel:`Snap to grid lines too`, onto grid lines
as well.
