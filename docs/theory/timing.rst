Correcting the timing
=====================

With its *Timing* flag on, a stretch is not pitch-shifted: it is **replayed at the right speed**.
The file is read along the programme time :math:`\tau = \int \hat r\,dt`
(:doc:`model`), which is a resampling at a varying rate. Pitch and timing come right together, and
there is no phase vocoder in the way: with a perfect estimate of :math:`\hat r` the operation is
the exact inverse of what the transport did.

The time map
------------

Over a stretch, :math:`\hat r` is known at knots :math:`k_0 = 0 < k_1 < \dots < k_K` (in input
samples from the start of the stretch) with values :math:`r_i`, and is linear in between. Its
integral, the programme time in samples, is therefore quadratic in each segment:

.. math::

   \tau(p) = \tau_i + r_i\,(p - k_i) + \frac{s_i}{2}\,(p - k_i)^2 , \qquad
   s_i = \frac{r_{i+1} - r_i}{k_{i+1} - k_i} ,

for :math:`k_i \le p \le k_{i+1}`, with :math:`\tau_0 = 0` and
:math:`\tau_{i+1} = \tau_i + (k_{i+1} - k_i)(r_i + r_{i+1})/2`.

Output sample :math:`m` is the input at the position :math:`p` where :math:`\tau(p) = m`. With
:math:`c = m - \tau_i` in the segment that contains it, the quadratic has the closed solution

.. math::

   \rho = \sqrt{r_i^2 + 2 s_i c} , \qquad p = k_i + \frac{2c}{r_i + \rho} ,

written in the form that stays accurate when :math:`s_i \to 0`; :math:`\rho` is the ratio at that
position. Every output sample is computed on its own, so the work is spread over all the cores.

.. figure:: /fig/varispeed.png
   :alt: The time map of a stretch, and the interpolation kernel in time and in frequency

   Left: where each output sample reads the input, for a stretch that ran 2 % fast in its middle
   (the difference from a straight line is exaggerated 20 times). Centre and right: the
   interpolation kernel and its frequency response, at ratio 1 and where the audio is sped up by
   25 %.

Whole samples
-------------

The stretch comes out :math:`\tau_K` samples long, in general not a whole number. So that the audio
around the stretch can be copied as it is, the length is rounded to
:math:`n = \operatorname{round}(\tau_K)` and the ratio is corrected to give exactly that:

.. math::

   r_i \leftarrow r_i + (n - \tau_K)\,\frac{u_i}{\int u} , \qquad
   u(k) = \sin^2 \frac{\pi k}{k_K} .

The weight :math:`u` vanishes at both ends, so the ratio is still exactly what it was at the edges
of the stretch. The correction amounts to at most half a sample over the whole stretch: a few parts
in a million of the speed for a stretch of a few seconds, less for a longer one.

Reading between the samples
---------------------------

The input at a fractional position :math:`p` is interpolated with a windowed sinc:

.. math::

   y[m] = \frac{\sum_j h\bigl( (j - \operatorname{frac} p)\,f_c \bigr)\ x[\lfloor p \rfloor + j]}
               {\sum_j h\bigl( (j - \operatorname{frac} p)\,f_c \bigr)} ,
   \qquad
   h(u) = \operatorname{sinc}(u)\ \frac{I_0\bigl( \beta \sqrt{1 - (u/Z)^2} \bigr)}{I_0(\beta)}
   \quad (|u| < Z) ,

a sinc under a Kaiser window with :math:`Z = 32` zero crossings on each side and
:math:`\beta = 10`: flat to about nine tenths of the Nyquist frequency, with images about 100 dB
down. Dividing by the sum of the weights gives exactly unit gain at every position.

:math:`f_c = \min(\rho, 1)` is the cutoff. Where the audio is slowed down (:math:`\rho > 1`) the
kernel is the plain one, 64 taps. Where it is sped up (:math:`\rho < 1`) the input is read in
steps larger than a sample, and what lies above the new Nyquist frequency would fold back: the
kernel is widened by :math:`1/\rho`, which lowers its cutoff by as much.

The kernel is tabulated at 2048 points per zero crossing and read with linear interpolation, good
to about :math:`10^{-7}`.

Putting the file together
-------------------------

- The samples between the stretches are copied bit for bit, shifted by the samples gained or lost
  before them.
- Stretches that overlap have their deviations added, as in the pitch correction.
- A file with both kinds of stretch is rendered in two passes: the phase vocoder first, on the
  pitch-only stretches (the ratio is 1 on the others), then the resampling of the timed ones, on
  the result.
- All channels are read at the same positions.

The corrected file has its own time axis. A piecewise-linear map between the two, with knots at the
knots of the stretches, converts either way. The app keeps every plot on the time of the source:
the corrected spectrogram and the residual are brought back through the map, and so is the
position of playback.

Cost
----

About 70 ns per output frame on a laptop processor, all cores busy: two minutes of 192 kHz stereo
take under two seconds.
