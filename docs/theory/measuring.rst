Measuring the speed
===================

The measurement turns the recording into one curve, :math:`e(t)`: the deviation of the speed at
every instant. It has five parts: a spectrogram, the search for candidate tones, the tracking of
each one, its nominal frequency and its classification; then the tones are combined.

The spectrogram
---------------

The channels are averaged, and a short-time Fourier transform is taken with a window of
:math:`N` samples every :math:`H` samples:

.. math::

   X_m[k] = \sum_{n=0}^{N-1} w[n]\, x[mH + n]\, e^{-2\pi i k n / N} .

Only the magnitude is kept, in dB relative to a full-scale sine,
:math:`L_m[k] = 20 \log_{10} \bigl( 2\,|X_m[k]| / \sum_n w[n] \bigr)`, and only between
:ref:`Band min <set-fmin>` and :ref:`Band max <set-fmax>`. Frame :math:`m` is centred at
:math:`t_m = (mH + N/2)/f_s`.

The window length is chosen from the sample rate :math:`f_s` so that a slice lasts about 85 ms
whatever the rate:

.. math::

   N = 2^{\operatorname{round}(\log_2 (0.085\, f_s))} , \qquad H = N/8 ,

that is 4096 points at 44.1 and 48 kHz, 8192 at 96 kHz, 16384 at 192 kHz. The bins are then about
:math:`f_s/N \approx 11.7` Hz apart at every rate, and the frames 10.7 ms apart. The window
:math:`w` is a Hann window, or a Blackman-Harris one for a weak tone next to a loud one (its side
lobes are 92 dB down instead of 31, its main lobe twice as wide).

To bound memory on long files, the spectrogram is limited to :math:`2 \cdot 10^8` cells: beyond
that the hop :math:`H` is raised, and the app says so.

Candidate tones
---------------

A reference tone is present all the time, at nearly the same frequency. The search looks at the
90th percentile of the level of each bin over time, :math:`P[k]`. A median over time would miss a
tone that spends part of the time away from its nominal frequency; the 90th percentile still shows
it. A noise floor :math:`F[k]` is the running median of :math:`P` over 31 bins. Candidates are the
local maxima of :math:`P - F` that exceed :ref:`Min prominence <set-prominence>` (6 dB), at least 3
bins apart; the 32 most prominent are kept.

Tracking
--------

Each candidate, of frequency :math:`f_c`, is followed frame by frame. Searching one wide window in
every frame would let the track jump to any louder neighbour; following the tone from where it was
copes with large deviations without that.

- The track never leaves the band :math:`f_c (1 \pm \text{Search}/100)`, 15 % by default and at
  least 8 bins each side. The median level of that band in each frame is the local noise
  :math:`\nu_m`.
- Tracking starts at the frame where the tone, within 0.5 % of :math:`f_c`, stands highest over the
  noise (or at the frame that was double-clicked), and walks forward, then backward.
- In frame :math:`m`, with :math:`\hat f` the last good estimate, the peak is searched within
  :math:`\pm 0.5\,\%` of :math:`\hat f` (at least 4 bins). Among the bins :math:`k` of that
  window, the one chosen maximises

  .. math::

     L_m[k] - 0.5\ \text{dB} \cdot |k - \hat k| ,

  a penalty of half a dB per bin of distance from the last estimate, which keeps a weak tone from
  wandering onto noise peaks.
- The *confidence* of the frame is :math:`L_m[k] - \nu_m`. Under 6 dB, or with the maximum on the
  edge of the window, the frame is marked missing. After a miss the window widens, up to four
  times, and 3 dB more are asked to lock again.

.. _theory-precision:

**Between the bins.** The frequency of the peak is refined by fitting a parabola through the level
of the peak bin and of its two neighbours, :math:`a, b, c`:

.. math::

   \delta = \frac{1}{2}\,\frac{a - c}{a - 2b + c} , \qquad
   f_\text{obs} = (k + \delta)\,\frac{f_s}{N} .

On a steady tone this locates the peak to a few hundredths of a bin, a fraction of a hertz.

.. figure:: /fig/peak.png
   :alt: The level of three bins around a tone and the parabola through them

   Three bins around a tone, the parabola through them, and the true frequency.

A fraction of a hertz is a small error on a high tone and a large one on a low tone: in cents, an
error :math:`\Delta f` at frequency :math:`f` is :math:`1731\,\Delta f / f`. With 0.3 Hz, that is
0.03 cents at 15 kHz, 1.2 cents at 440 Hz and 10 cents at 50 Hz. Hence the advice to prefer a high
reference tone.

The time resolution is set by the window: wobbles faster than about :math:`f_s / N` (12 Hz) are
averaged out inside one slice. A shorter slice follows faster flutter and needs a stronger tone.

The tracker is written in Rust and several tones are followed in parallel.

Nominal frequency
-----------------

The nominal frequency of a tone is taken where the tone rests:

1. :math:`f_0 \leftarrow \operatorname{median}(f_\text{obs})`, and
   :math:`e = f_\text{obs}/f_0 - 1`;
2. the *stable* frames are those with :math:`|e| \le \max(2\sigma, 10^{-5})`, where
   :math:`\sigma = 1.4826 \cdot \operatorname{median}|e - \operatorname{median}(e)|` is a robust
   estimate of the spread (it ignores the excursions);
3. :math:`f_0 \leftarrow` the median of :math:`f_\text{obs}` over the stable frames.

When the tone never rests (continuous wow), this is the median speed of the recording. The user can
type the true value instead.

Classification
--------------

Not every persistent peak is a usable reference. With :math:`d_m = |e_{m+1} - e_m|` the change
from one frame to the next:

- a track is **unstable**, and dropped, if fewer than 60 % of its frames were tracked or if
  :math:`\operatorname{median}(d) > 5 \cdot 10^{-4}`: partials of the music fail this, as they
  come and go and carry vibrato;
- its noise is :math:`\eta = 1.4826 \cdot \operatorname{median}(d)/\sqrt 2`, and its excursion
  :math:`E` the 99th percentile of :math:`|e - \operatorname{median}(e)|`;
- it is **moving** if :math:`E > \max(6\eta,\ 2 \cdot 10^{-3})`, that is if it strays by more than
  0.2 % (3.5 cents) and clearly more than its own noise; otherwise it is **fixed**.

Candidates that end on the same tone (within 0.5 %) are merged, and up to 12 references are kept.
The moving ones are switched on.

Combining the tones
-------------------

The deviation of the recording is the median, frame by frame, of the deviations of the tones that
are switched on:

.. math::

   e_\text{meas}[m] = \operatorname{median}_j\ e_j[m] ,

with the frames no tone was tracked in filled by linear interpolation. With two tones the median is
their mean; with three or more it ignores one tone that goes astray.

By hand
-------

What is drawn with the pencil is a list of pieces, each a polygonal line through points
:math:`(t_i, e_i)`. On the spectrogram a point is read as a frequency and converted with the
nominal frequency of the tone it is drawn on, :math:`e_i = f_i/f_0 - 1`; on the deviation plot it
is read in cents. Where a piece exists it replaces the measurement:

.. math::

   e[m] = \begin{cases} e_\text{hand}(t_m) & \text{where something was drawn} \\
          e_\text{meas}[m] & \text{elsewhere.} \end{cases}

Everything downstream reads :math:`e`. With nothing measured at all, a drawing is held constant
past its two ends, so that the fades of its stretch bring the correction in and out smoothly.

The *quantized* pencil reduces a freehand stroke to one point per step :math:`\Delta`: the points
of the stroke are grouped by :math:`\operatorname{round}(t/\Delta)` and each group is replaced by
its average, at the time :math:`\Delta \cdot \operatorname{round}(t/\Delta)`. The step is the
round number (1, 2 or 5 times a power of ten) that fits in ten pixels at the current zoom, or the
time step of the grid.

On a real 71-second transfer whose speed error was 40.9 cents RMS, tracing the 16 kHz reference by
hand with one point every 0.5, 0.2 and 0.05 s left 1.5, 0.5 and 0.4 cents RMS: a careful hand gets
within a cent of the automatic measurement.
