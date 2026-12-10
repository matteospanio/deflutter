# deflutter

[![CI](https://github.com/matteospanio/deflutter/actions/workflows/ci.yml/badge.svg)](https://github.com/matteospanio/deflutter/actions/workflows/ci.yml)
[![Docs](https://github.com/matteospanio/deflutter/actions/workflows/docs.yml/badge.svg)](https://matteospanio.github.io/deflutter/)
[![License: GPL v3](https://img.shields.io/badge/license-GPLv3-blue.svg)](LICENSE)

**deflutter** is a desktop app that corrects frequency drift (wow, flutter, tape-speed anomalies) in
audio recordings.

It needs a stable tone that was recorded together with the program: a pilot tone, mains hum, bias
leakage, a test tone. deflutter tracks that tone and measures how far it deviates from its nominal
frequency. It then pitch-corrects the whole recording by the same ratio, wherever the deviation
occurred. The sample count and the timing of every event stay the same, unless you ask for the timing
to be corrected too: the stretches you flag are then replayed at the right speed, and the file changes
length.

Processing is deterministic and runs on your computer: no AI, no machine learning, no cloud.

![deflutter after one click on Correct: the two wobbly tones at the top of the spectrogram are the reference, the orange curve is the speed error that was removed, the green one is what is left](docs/img/corrected.png)

**Documentation: <https://matteospanio.github.io/deflutter/>** (tutorial, manual, and how the correction works).

## Download

| Platform | File |
|---|---|
| Windows 10/11 (64-bit) | [deflutter-windows-x64.exe](https://github.com/matteospanio/deflutter/releases/latest/download/deflutter-windows-x64.exe) |
| macOS, Apple Silicon (M1 or newer) | [deflutter-macos-arm64.zip](https://github.com/matteospanio/deflutter/releases/latest/download/deflutter-macos-arm64.zip) |
| macOS, Intel | [deflutter-macos-x86_64.zip](https://github.com/matteospanio/deflutter/releases/latest/download/deflutter-macos-x86_64.zip) |
| Linux x86_64 (glibc 2.35 or newer: Ubuntu 22.04+, Debian 12+, Fedora 36+, …) | [deflutter-linux-x86_64.tar.gz](https://github.com/matteospanio/deflutter/releases/latest/download/deflutter-linux-x86_64.tar.gz) |

These links always point to the latest release. Older versions and release notes are on the
[releases page](https://github.com/matteospanio/deflutter/releases).

## Installation

The downloads are self-contained: Python and every library are bundled, and there is no installer.
The binaries are not code-signed, so your system will warn you the first time you run one.

### Windows

1. Download `deflutter-windows-x64.exe` and double-click it.
2. If SmartScreen says *"Windows protected your PC"*, click **More info → Run anyway**.

The first start takes a few seconds while the app unpacks itself.

### macOS

1. Download the zip for your Mac and double-click it to extract `deflutter.app`.
2. Move `deflutter.app` to *Applications*.
3. The first time, **right-click the app → Open → Open**. A plain double-click is refused for apps
   from unidentified developers.
4. If macOS says the app *"is damaged and can't be opened"*, remove the download quarantine flag:

   ```sh
   xattr -dr com.apple.quarantine /Applications/deflutter.app
   ```

### Linux

```sh
tar -xzf deflutter-linux-x86_64.tar.gz
./deflutter                      # or: ./deflutter recording.wav
```

If the app fails with *"could not load the Qt platform plugin xcb"*, install the XCB cursor library.
On Debian/Ubuntu: `sudo apt install libxcb-cursor0`. Fedora: `sudo dnf install xcb-util-cursor`.

### From source (any platform)

You need Python 3.12 or newer, [uv](https://docs.astral.sh/uv/) and a Rust toolchain
([rustup](https://rustup.rs/)): the signal-processing kernels are written in Rust and compiled on install.

```sh
git clone https://github.com/matteospanio/deflutter.git
cd deflutter
uv sync
uv run deflutter
```

With plain pip instead: `pip install .` then `deflutter` (Rust is needed here too).

## Using it

Open a recording (drop it on the window) and press **Correct**. deflutter finds the reference tones,
decides what to correct and renders a preview. Compare it with the original (Space plays, Shift+B
switches between the two), then export it as WAV or FLAC. The original file is never modified.

There are three ways to work, and they mix freely:

- **One button.** *Correct* does everything and reports the speed error before and after.
- **Step by step.** *Find tones*, then *Whole selection* or *Only anomalies*, then *Correct*. Every
  choice the app made sits in a table, where you can change it.
- **By hand.** Trace the wobbling tone with the pencil, on the spectrogram or on the deviation plot,
  and retouch a selection with *Interpolate*, *Smooth*, *No correction* or *Reset to automatic*.
  Guides pulled out of the rulers and a fixed grid steady the hand.

Keys and views follow iZotope RX wherever it has the same command. F1 opens a quick guide in the
window.

**The [documentation](https://matteospanio.github.io/deflutter/)** has:

- a [tutorial](https://matteospanio.github.io/deflutter/tutorial/) in nine short chapters, with screenshots and animations of every step;
- a [manual](https://matteospanio.github.io/deflutter/manual/) to look things up: the window, the tools, every setting, the keys;
- [how the correction works](https://matteospanio.github.io/deflutter/theory/): the signal processing, with its formulas.

## How it works

A tape running at `r` times its speed multiplies every frequency by `r`. A tone that should be
constant shows that ratio directly: `e(t) = f_obs(t)/f0 − 1`. deflutter measures it by following the
tone on a spectrogram, smooths it into a correction profile `ê(t)` and divides every frequency by
`r(t) = 1 + ê(t)`:

- with a phase vocoder that stays on the frame grid of the input, which corrects the pitch and keeps
  the length;
- or, for the stretches flagged *Timing*, by resampling along `r` (varispeed), which corrects pitch
  and timing together and changes the length.

With several reference tones, a stretch is corrected automatically only if they all bend together:
otherwise the cause is not a speed change. Outside the corrected stretches the output is
bit-identical to the input. The tone tracker, the phase vocoder and the resampler are written in Rust
(`native/`) and use every core.

The details, with the formulas, are in [How the correction works](https://matteospanio.github.io/deflutter/theory/). The design document
this follows is the Italian *AFC Studio* project plan, not included in this repository.

## Limitations

- The correction is global: fixed tones added after the recording are shifted during anomalies. You
  can exclude them from the estimate, but removing them would need a different, additive model.
- It needs a reference tone in the recording. Estimating the wow from the music itself is out of
  scope.
- Fast flutter is limited by the analysis slices, about 85 ms long at every sample rate.
- The whole file is held in memory, twice once a preview is rendered (original and corrected): about
  7 GB at the peak for 30 minutes of 192 kHz stereo.
- A recording that wobbles all the time has no stable stretch to learn the nominal speed from: the
  median speed is taken as correct unless you type the true `f0`.
- Not implemented yet:
  - the pencil outside the range the tones were found on;
  - resampling or channel changes on export;
  - automatic cache cleanup.

## Development

```sh
uv sync                                  # dependencies + builds the Rust extension (needs cargo)
uv run pytest -q                         # numerical tests on synthetic signals
uv run python -m deflutter.audio demo/   # synthetic test WAVs: step, gaussian, ramp, multi, wow, nonglobal
uv run deflutter --smoke-test            # build the window without showing it, run a render, exit
uv run --group docs sphinx-build -W -b html docs docs/_build/html   # the documentation
uv run --group docs python docs/media.py # its screenshots and animations, taken from the real window
```

`uv sync` rebuilds the extension whenever a Rust file changes. Notes for contributors (and coding
agents) are in [AGENTS.md](AGENTS.md).

| Path | Contents |
|---|---|
| `deflutter/analysis.py` | STFT, tracking, detection, profiles |
| `deflutter/correction.py` | Phase-vocoder render and varispeed (call the Rust kernels) |
| `deflutter/audio.py` | Audio I/O and the synthetic signal generator |
| `deflutter/store.py` | SQLite and the cache |
| `deflutter/plot.py` | Spectrogram and deviation plots |
| `deflutter/ui.py` | Main window |
| `deflutter/guide.py` | Every setting, tool and action with its help text: the window, the quick guide and the manual are built from it |
| `docs/` | The documentation (Sphinx), published on GitHub Pages by the [Docs workflow](.github/workflows/docs.yml) |
| `native/core` | `deflutter-core`: tone tracker, phase vocoder and resampler in pure Rust, no Python types |
| `native/py` | PyO3 bindings: the `deflutter._native` module |
| `tests/reference.py` | The original NumPy kernels, kept to check the Rust ones against |

**Building a binary locally** (the same command CI uses; output in `dist/`):

```sh
uv run --with pyinstaller pyinstaller --noconfirm --windowed --onefile --name deflutter \
  --paths . --collect-data pyqtgraph deflutter/__main__.py
```

**Releasing.**
1. Bump the version in `pyproject.toml` and `deflutter/__init__.py`.
2. Push a tag:

   ```sh
   git tag v0.2.0 && git push origin v0.2.0
   ```

The [CI workflow](.github/workflows/ci.yml) then does the rest:
- runs the tests;
- builds the Windows, macOS (Apple Silicon and Intel) and Linux binaries;
- smoke-tests each binary;
- publishes them as a GitHub release.

The asset names never change, so the download links above always serve the newest version. To build
the binaries without releasing, run the workflow manually from the *Actions* tab; they appear as
workflow artifacts.

### Validation

- **Synthetic signals** (`tests/`):
  - tracking error under 1 Hz;
  - anomaly edges within 1–2 analysis hops;
  - profile RMS error under 10 % of the peak;
  - residual deviation reduced by 40–46 dB;
  - the sample count is unchanged, both channels are corrected and the stereo image is preserved;
  - renders are deterministic;
  - when a single component deviates, the anomaly is flagged and not corrected automatically;
  - continuous wow: detection finds no anomaly, *Whole selection* reduces the deviation by more than 20 dB;
  - the Rust tracker is bit-identical to the original NumPy one, and the Rust render and varispeed
    agree with it within 1e-6.
- **A real 96 kHz recording** of 71 seconds:
  - the two reference tones are found as *moving*, and the four machine tones as *fixed*;
  - all 4 anomalies are coherent across both references;
  - the residual deviation drops from 63.4 to 0.6 cents RMS (−41 dB); with *Whole selection* on the whole file,
    from 40.9 to 0.3 cents RMS (−42 dB);
  - with the timing corrected too, 40.9 to 0.25 cents RMS, and the file comes out 0.648 s longer.
- **A synthetic 10-minute 192 kHz stereo file with growing continuous wow** (laptop, Intel i5-1235U):
  - detection only catches 46 fragments at the end;
  - *Whole selection* reduces the deviation from 12.3 to 0.17 cents RMS (−37 dB);
  - times: analysis 9 s, render 34 s (about 100 s for 30 minutes), peak memory 3.6 GB.

## License

Copyright © 2026 Matteo Spanio.

deflutter is free software: you can redistribute it and/or modify it under the terms of the GNU
General Public License as published by the Free Software Foundation, either version 3 of the License,
or (at your option) any later version. It is distributed in the hope that it will be useful, but
WITHOUT ANY WARRANTY; see [LICENSE](LICENSE) for the full text.
