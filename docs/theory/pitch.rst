Correcting the pitch
====================

The pitch-only correction must divide every frequency by :math:`\hat r(t)` while leaving every
sample at its instant. deflutter does it with a **phase vocoder** that works on the frame grid of
the input: frames are taken and put back at the same positions, and only their spectrum is moved.
The number of samples cannot change, by construction.

Frames
------

Over each region to correct, frames of :math:`N` samples
(:ref:`Slice length <set-pv_fft>`, 4096) are taken every :math:`H = N/\text{overlap}` samples
(:ref:`Overlap <set-pv_overlap>` 8, so 512), under a Hann window :math:`w`, and transformed:
:math:`X_m[k]`, with magnitude :math:`A_m[k]` and phase :math:`\varphi_m[k]`. Each frame
:math:`m` has its ratio :math:`r_m`, the value of :math:`\hat r` at the centre of the frame.

The output frames :math:`Y_m` are transformed back, windowed again and overlap-added; the sum is
divided by :math:`\sum w^2`, which makes the chain an identity when nothing is changed.

Moving the spectrum
-------------------

Dividing frequencies by :math:`r_m` means that output bin :math:`k` must hold what the input has at
the position :math:`q = k\,r_m`, in general between two bins.

**Magnitude.** It is read by linear interpolation, and is zero where :math:`q` falls beyond the
Nyquist bin:

.. math::

   B_m[k] = A_m(k\,r_m) .

**Frequency.** The phase of a bin turns at the frequency of the component that falls in it, which
is not the centre of the bin. That *instantaneous frequency* is recovered from how much the phase
advanced since the previous frame, compared to what the centre frequency
:math:`\omega_k = 2\pi k/N` would give:

.. math::

   \omega^\text{inst}_m[k] = \omega_k +
   \frac{\operatorname{princarg}\bigl( \varphi_m[k] - \varphi_{m-1}[k] - \omega_k H \bigr)}{H} ,

where :math:`\operatorname{princarg}` brings an angle into :math:`(-\pi, \pi]`. The frequency
wanted in output bin :math:`k` is the one found at :math:`q`, divided by the ratio:

.. math::

   \omega^\text{out}_m[k] = \frac{\omega^\text{inst}_m(k\,r_m)}{r_m} .

.. figure:: /fig/vocoder.png
   :alt: The magnitude of a frame before and after the frequency mapping, with its peaks and their regions

   One frame before (grey) and after (orange) the mapping, for a ratio exaggerated to 1.06. Each
   peak of the output carries the bins around it: the dotted lines are the borders of their
   regions.

Phases
------

The output needs phases that continue those of the previous output frame, or the overlapping
frames would cancel each other. Advancing every bin on its own is the classic phase vocoder, and
sounds *phasey*: the bins that belong to one sinusoid drift apart. deflutter uses **identity phase
locking** (Laroche and Dolson, 1999):

1. the **peaks** of :math:`B_m` are found (local maxima);
2. only the peaks are propagated: for a peak :math:`p`,

   .. math::

      \psi_m[p] = \psi_{m-1}[p] + H\,\omega^\text{out}_m[p] ;

3. every other bin belongs to its nearest peak :math:`p(k)` (the borders lie midway between
   peaks) and keeps the phase relation it had with that peak in the input:

   .. math::

      \psi_m[k] = \psi_m[p(k)] + \varphi_m[q_k] - \varphi_m[q_{p(k)}] ,
      \qquad q_k = \operatorname{round}(k\,r_m) .

The main lobe of each sinusoid thus moves as a rigid block, as it does in a real spectrum.

**Attacks.** A sharp attack has all its bins in phase at the instant of the attack; a propagated
phase would smear it. A peak whose magnitude rose by more than 6 dB since the previous frame
(:ref:`Keep attacks sharp <set-transient>`) is restarted from the input phase,
:math:`\psi_m[p] = \varphi_m[q_p]`.

Coming back to the original
---------------------------

Outside the stretches the output must be the input, sample for sample. But inside a stretch the
output phases have drifted away from those of the input, and switching back abruptly would click.

Every frame therefore carries a factor :math:`\kappa_m \in [0, 1]` that scales the *offset* of the
output phase from the input phase:

.. math::

   \psi_m[k] \leftarrow \varphi_m[q_k] +
   \kappa_m \operatorname{princarg}\bigl( \psi_m[k] - \varphi_m[q_k] \bigr) .

Inside a stretch :math:`\kappa = 1`. After it, a gain :math:`g(t)` falls linearly from 1 to 0 over
the :ref:`Resync time <set-tail_s>` (1 s), and :math:`\kappa_m = g_m / g_{m-1}`, so that the
product of the factors applied to the offset so far is :math:`g` itself: the offset fades out
linearly. When :math:`\kappa` reaches 0 the frame is passed through untouched and the phase
recursion starts afresh.

.. figure:: /fig/resync.png
   :alt: The gain of the phase offset inside and after a stretch

   The share of the phase offset that is kept: all of it inside the stretch, then a linear fade
   over the resync time.

An offset of at most :math:`\pi` faded over :math:`T` seconds shifts the frequency by at most
:math:`1/(2T)` Hz while it fades: half a hertz with the default second.

Rendered regions start two slices (:math:`2N` samples) before the stretch and end two slices after
its resync; only the samples with full overlap-add support are written. Everything else in the file is not computed at
all: it is the input.

Stereo
------

Channels processed independently would drift apart in phase and the stereo image would wander. The
phase trajectory :math:`\psi` is computed once, on the sum of the channels, and each channel
:math:`c` keeps its own magnitude and its own phase offset from the sum:

.. math::

   Y^{(c)}_m[k] = A^{(c)}_m(k\,r_m)\ \exp i\bigl( \psi_m[k] + \varphi^{(c)}_m[q_k] - \varphi_m[q_k] \bigr) .

Implementation
--------------

The phase recursion is sequential by nature: each frame needs the phases of the one before. The
rest (the transforms, the magnitudes, the instantaneous frequencies) is not. The renderer, written
in Rust, runs as a pipeline over blocks of 64 frames: while one core runs the recursion on a
block, the others analyse the next block and synthesise the previous one. Memory does not grow
with the length of the region, and the result does not depend on the number of cores.

Limits
------

- A phase vocoder is not transparent. On dense material a slight loss of presence can be heard on
  the corrected stretches; a longer slice or a higher overlap reduces it, and
  :doc:`correcting the timing too <timing>` avoids the vocoder altogether.
- The ratio is taken as constant within a frame (85 ms at 48 kHz with the default slice), so
  flutter faster than a few hertz is corrected on average only.
- Magnitudes are interpolated linearly between bins: negligible for the ratios of real transports
  (a few per cent), it would not do for large transpositions.

.. rubric:: Reference

J. Laroche and M. Dolson, "Improved phase vocoder time-scale modification of audio", *IEEE
Transactions on Speech and Audio Processing*, 7(3), 1999.
