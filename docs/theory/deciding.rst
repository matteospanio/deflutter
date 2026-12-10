Deciding what to correct
========================

From the deviation :math:`e(t)` this step produces the *stretches* to correct and, over each one,
the smooth curve :math:`\hat e(t)` that will be removed.

The normal jitter
-----------------

Even a good transport is never perfectly steady, and the measurement has its own noise. Their size
is estimated on the curve itself, robustly, so that the anomalies do not inflate it:

.. math::

   \sigma = 1.4826 \cdot \operatorname{median}\,\bigl| e - \operatorname{median}(e) \bigr| .

Two levels follow, the *trigger* and the *release* (the dashed lines of the deviation plot):

.. math::

   \theta_\text{on} = \max(k_\text{on}\,\sigma,\ 5 \cdot 10^{-4}) , \qquad
   \theta_\text{off} = \max(k_\text{off}\,\sigma,\ 2.5 \cdot 10^{-4}) ,

with :math:`k_\text{on} = 4` (:ref:`Trigger <set-k_on>`) and :math:`k_\text{off} = 2`
(:ref:`Release <set-k_off>`). The floors, about 0.9 and 0.4 cents, keep a perfectly steady tone
from triggering on nothing.

Anomalies
---------

:guilabel:`Only anomalies` applies hysteresis to :math:`|e|`:

1. the candidate stretches are the runs of frames with :math:`|e| > \theta_\text{off}`;
2. a run is an anomaly if it contains at least :ref:`Min duration <set-min_dur_ms>` (100 ms) of
   consecutive frames with :math:`|e| > \theta_\text{on}`;
3. each anomaly is widened by :ref:`Fade in/out <set-roll_ms>` (150 ms) on both sides, the room
   for its fades;
4. anomalies closer than :ref:`Gap fill <set-gap_ms>` (300 ms) are merged.

.. figure:: /fig/detection.png
   :alt: Hysteresis detection on the absolute deviation, and the faded profile

   Top: :math:`|e|` with the two levels; the anomaly lasts from the first to the last crossing of
   the release level, plus the fades. Bottom: the measured deviation and the correction profile,
   faded to zero at both ends.

:guilabel:`Whole selection` skips all of this: one stretch covers the selection, clipped to the
frames where there is something to go by.

**The automatic choice.** :guilabel:`Correct` finds the anomalies and computes what they would
leave behind: the RMS of :math:`e` over the frames outside them. If that exceeds one cent
(:math:`5.8 \cdot 10^{-4}`), the whole selection is corrected instead.

The correction profile
----------------------

Over a stretch :math:`[t_a, t_b]` the correction is the measured curve, smoothed and faded:

.. math::

   \hat e(t) = g \cdot w(t) \cdot \bigl( \mathcal{L}_{f_c} e \bigr)(t) .

**Smoothing.** :math:`\mathcal{L}_{f_c}` is a low-pass filter applied forward and backward, so
that it has no delay: a second-order Butterworth, whose two passes give
:math:`|H(f)|^2 = 1 / (1 + (f/f_c)^4)`, the response of a smoothing spline at a cost linear in the
length of the curve. The cutoff is :math:`f_c = 1/(2\pi T)` for a
:ref:`Smoothing <set-smooth_ms>` of :math:`T` seconds. On *auto*, :math:`T = N/(2\pi f_s)`, which
puts the cutoff at :math:`f_s/N`: what is removed is only what the measurement window could not
resolve anyway.

**Keeping the drift.** With :ref:`Keep drift <set-drift_s>` at :math:`D` seconds, the slow part of
the curve is taken out of the correction:

.. math::

   \hat e \leftarrow \hat e - \mathcal{L}_{1/D}\,\hat e .

**Fades.** :math:`w(t)` is a raised cosine over the fade time :math:`\rho` at each end,

.. math::

   w(t) = \tfrac{1}{2} - \tfrac{1}{2} \cos\Bigl( \pi \cdot \min\bigl(1,\ \tfrac{t - t_a}{\rho},\
   \tfrac{t_b - t}{\rho} \bigr) \Bigr) ,

so that the ratio is exactly 1 at the edges and the corrected audio joins the untouched audio
without a step. An end that coincides with the start or the end of the file is not faded.

**Intensity.** :math:`g` is the *Intensity* of the stretch.

The speed ratio handed to the correction is 1 outside the stretches and the sum of the profiles
inside:

.. math::

   \hat r(t) = 1 + \sum_i \hat e_i(t) .

.. _theory-coherence:

The coherence check
-------------------

The model says that every reference tone deviates by the same ratio. Over each stretch the check
compares the *curves* of the tones, not their averages (over a continuous wow every tone averages
zero, whatever it does).

Take the frames of the stretch where :math:`|e| > \theta_\text{off}` (its core), and the tones
tracked over at least a quarter of them. With :math:`\bar e[m]` their median in each frame:

.. math::

   d_j = \operatorname{rms}_m \bigl( e_j[m] - \bar e[m] \bigr) , \qquad
   \ell = \operatorname{rms}_m\ \bar e[m] .

The stretch is **coherent** if

.. math::

   \max_j d_j \le \max\bigl( 5 \cdot 10^{-4},\ \gamma\,\ell \bigr) ,

with :math:`\gamma` the :ref:`Agreement <set-coh_tol>` (25 %); **incoherent** otherwise;
**unverified** when fewer than two tones are available.

After :guilabel:`Only anomalies`, a stretch is switched on if it is coherent, or if it is
unverified and no fixed tone exists to contradict the only moving one. Stretches the user asked
for (:guilabel:`Whole selection`, :guilabel:`Add selection`, anything drawn by hand) are always
switched on.
