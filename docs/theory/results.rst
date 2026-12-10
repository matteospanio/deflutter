Checking the result
===================

Measuring again
---------------

After every render the reference tones are tracked again, in the corrected audio, with the settings
of the first measurement. Their combined deviation is the *residual* (green curve), and the line
under the :guilabel:`Correct` button compares, over the corrected stretches,

.. math::

   \operatorname{rms}(e) \ \to\ \operatorname{rms}(e_\text{after}) , \qquad
   \text{reduction} = 20 \log_{10} \frac{\operatorname{rms}(e)}{\operatorname{rms}(e_\text{after})}
   \ \text{dB} .

Two cases are left out of the figure:

- frames **drawn by hand**: there the user overruled the tracker, which would only repeat on the
  result the mistake it made on the source;
- recordings with **no tracked tone** (by hand alone): nothing can be measured, and the app says
  so.

When the timing was corrected, the residual is measured on the corrected file and brought back to
the time axis of the source through the time map.

What to expect
--------------

.. list-table::
   :header-rows: 1
   :widths: 46 18 18 18

   * - Recording
     - Before
     - After
     - Reduction
   * - *tape* of the tutorial (continuous wow and two accidents), whole file
     - 9.48
     - 0.07
     - 42.9 dB
   * - *steady* of the tutorial, three anomalies
     - 17.65
     - 0.10
     - 45.1 dB
   * - the same, timing corrected too
     - 17.65
     - 0.03
     - 54.9 dB
   * - a real 71 s transfer at 96 kHz, whole file
     - 40.90
     - 0.33
     - 41.9 dB
   * - the same, timing corrected too (0.648 s longer)
     - 40.90
     - 0.25
     - 44.2 dB
   * - the same, its four anomalies only
     - 63.43
     - 0.58
     - 40.9 dB
   * - 10 min at 192 kHz, continuous wow growing to 2 % (synthetic)
     - 12.3
     - 0.17
     - 37 dB

Speed error in cents RMS over the corrected stretches. A residual of a few tenths of a cent is the
floor of the measurement itself on real material.

The automated tests of the project check, on synthetic signals of known speed curve, that:

- tones are tracked to within 1 Hz, and the edges of anomalies found to within two frames;
- the correction profile matches the true curve to within 10 % of its peak;
- the deviation is reduced by 40 dB or more;
- the number of samples never changes without timing, and every sample outside the rendered
  regions is identical to the input;
- both channels of a stereo file get the same correction and the stereo image is preserved;
- an anomaly that only one component shows is flagged and not corrected automatically;
- a continuous wow is left alone by the anomaly detection and reduced by more than 20 dB by the
  whole-selection correction;
- renders are deterministic.

Limits
------

- **The correction is global.** Tones added after the recording are bent by it. They can be left
  out of the measurement, not out of the correction.
- **Fast flutter.** The measurement window (85 ms) averages out what is faster than about 10 Hz. A
  shorter window follows faster flutter and needs a stronger tone.
- **The reference decides the precision.** A low or weak tone gives a coarse or noisy curve; the
  smoothing hides the noise, not the lack of information.
- **No stable stretch, no absolute pitch.** Without a moment at the right speed the nominal
  frequency is the median of the recording, unless the true one is typed in.
- **No reference, no correction.** Estimating the wow from the music alone is outside the scope of
  deflutter.

Implementation notes
--------------------

The app is written in Python (NumPy, SciPy, Qt). The three kernels that do not vectorise (the tone
tracker, the phase vocoder, the varispeed resampler) are written in Rust, in a crate with no Python
dependency, and are checked against reference implementations in NumPy kept with the tests: the
tracker is bit-identical to its reference, the renders agree within :math:`10^{-6}`.

Measured on a laptop (Intel i5-1235U):

.. list-table::
   :header-rows: 1
   :widths: 60 40

   * - Operation
     - Time
   * - Tracking one tone, 71 s at 96 kHz
     - 4 to 18 ms
   * - Pitch correction, stereo, per frame
     - about 140 µs
   * - Pitch correction, 30 min at 96 kHz stereo
     - about 45 s
   * - Varispeed, 2 min at 192 kHz stereo
     - 1.75 s
   * - 10 min at 192 kHz stereo: open, find tones, correct, export
     - 2 s, 9 s, 45 s, 18 s
