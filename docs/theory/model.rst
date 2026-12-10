The model
=========

Speed, pitch and time
---------------------

Let :math:`s(\tau)` be the programme as it should sound, a function of *programme time*
:math:`\tau`. A transport that runs at :math:`r(t)` times its nominal speed (at recording or at
playback: only the ratio matters) delivers, at time :math:`t` of the transfer, the programme at the
time

.. math::

   \tau(t) = \int_0^t r(u)\,du ,

so that the file holds :math:`x(t) = s(\tau(t))`. Two things follow.

**Pitch.** A component of the programme at frequency :math:`f` appears in the file at the
instantaneous frequency

.. math::

   f_\text{obs}(t) = f \cdot r(t) .

Every component is multiplied by the same ratio at the same instant: the error is *global*. This is
the one assumption deflutter rests on, and the one it checks (:ref:`coherence <theory-coherence>`).

**Timing.** One second of the file holds :math:`r` seconds of programme. An event that should
happen at :math:`\tau` happens at the :math:`t` for which :math:`\tau(t) = \tau`: early where the
transport ran fast.

.. figure:: /fig/model.png
   :alt: Speed ratio, observed frequency of a tone and timing error over time

   A speed ratio :math:`r(t)` (top), the frequency at which it makes a 15 625 Hz tone appear
   (middle), and the timing error it accumulates (bottom).

The deviation
-------------

A reference tone of nominal frequency :math:`f_0` shows the ratio directly. deflutter works with
the relative deviation

.. math::

   e(t) = \frac{f_\text{obs}(t)}{f_0} - 1 , \qquad r(t) = 1 + e(t) ,

and shows it in cents, :math:`c = 1200 \log_2 (1 + e)`. One cent is :math:`e = 2^{1/1200} - 1
\approx 5.8 \cdot 10^{-4}`; a deviation of 1 % is 17.2 cents.

The two corrections
-------------------

Given an estimate :math:`\hat e(t)` of the deviation, and :math:`\hat r = 1 + \hat e`:

**Pitch only.** Every frequency is divided by the ratio,

.. math::

   f_\text{out} = \frac{f_\text{in}}{\hat r(t)} ,

while the time axis is left alone: the output has the samples of the input, one for one, and every
event keeps its instant. This is a time-varying pitch shift, done by a
:doc:`phase vocoder <pitch>`. It removes the pitch error and leaves the timing error

.. math::

   \delta(t) = \tau(t) - t = \int_0^t e(u)\,du .

**Pitch and timing.** The file is read along the programme time,

.. math::

   y(\tau) = x\bigl(t(\tau)\bigr) = s(\tau) ,

which undoes exactly what the transport did, pitch and timing together: this is
:doc:`varispeed <timing>`, done by resampling. The stretch then lasts :math:`\int \hat r\,dt`
instead of :math:`\int dt`: it grows by :math:`\int \hat e\,dt`.

What the model leaves out
-------------------------

- **Tones added after the recording** did not go through the transport: they do not move, and the
  correction, being global, bends them the other way. deflutter recognises them (*fixed*) and
  leaves them out of the measurement; it cannot leave them out of the correction.
- **Deviations that are not speed errors** (an instrument gliding, an oscillator drifting) move
  one component and not the others. The coherence check exists to keep the correction away from
  them.
- **Amplitude effects** of a faulty transport (dropouts, level changes) are not addressed.
