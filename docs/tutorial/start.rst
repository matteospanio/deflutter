Getting started
===============

What deflutter needs
--------------------

A tape or a disc that runs at the wrong speed, or at an unsteady one, bends every sound by the same
percentage at the same moment. At 2 % too fast, a 1000 Hz note sounds at 1020 Hz and a 50 Hz hum at
51 Hz. A tone that ought to stay still shows that bending directly, as a wobbly line on the
spectrogram: deflutter measures the wobble of that line and un-bends the whole recording by the same
amount.

So the recording must carry a **reference tone**: any steady tone that went through the same
transport as the programme. Usual ones are:

- a pilot tone or a test tone recorded on purpose;
- the bias leakage of the tape recorder;
- the line whistle of a television set near the microphone (15 625 Hz in Europe, 15 734 Hz in
  North America);
- the 19 kHz pilot of an FM stereo broadcast;
- mains hum (50 or 60 Hz) *recorded with the programme*. A low tone measures the speed coarsely:
  prefer a high one when there is a choice (:ref:`why <theory-precision>`).

Tones that were added after the recording, for instance by the playback machine or by the
converter, do not move with the tape. deflutter tells the two kinds apart and ignores the second.

Correcting wow from the music alone, without any reference tone, is outside what deflutter does.

Installing
----------

Download the file for your system from the
`latest release <https://github.com/matteospanio/deflutter/releases/latest>`_. Each download is
self-contained and there is no installer. The files are not code-signed, so the system warns you the
first time.

Windows
    Double-click ``deflutter-windows-x64.exe``. If SmartScreen says *Windows protected your PC*, click
    :guilabel:`More info`, then :guilabel:`Run anyway`. The first start takes a few seconds.

macOS
    Extract the zip for your Mac (``arm64`` for Apple Silicon, ``x86_64`` for Intel) and move
    ``deflutter.app`` to *Applications*. The first time, right-click the app and choose
    :guilabel:`Open`, twice. If macOS says the app is damaged, remove the quarantine flag::

        xattr -dr com.apple.quarantine /Applications/deflutter.app

Linux
    ::

        tar -xzf deflutter-linux-x86_64.tar.gz
        ./deflutter

    It needs glibc 2.35 or newer (Ubuntu 22.04, Debian 12, Fedora 36). If Qt cannot load its ``xcb``
    plugin, install ``libxcb-cursor0`` (Debian, Ubuntu) or ``xcb-util-cursor`` (Fedora).

From the source code
    With Python 3.12, `uv <https://docs.astral.sh/uv/>`_ and a Rust toolchain::

        git clone https://github.com/matteospanio/deflutter.git
        cd deflutter
        uv sync
        uv run deflutter

Opening a recording
-------------------

.. figure:: /img/start.png
   :alt: The start page

   The start page: drop a file on it.

Drop an audio file anywhere on the window, or press :guilabel:`New project from audio file…`
(:kbd:`Ctrl+O`). deflutter reads WAV, FLAC, AIFF, Ogg Vorbis, Opus and MP3, mono, stereo or
multichannel, at any sample rate.

Every file you open becomes a **project**. A project is saved by itself at every step, and the start
page lists the recent ones: double-click one to continue where you left it. The audio file is never
modified; the result is written to a new file when you export.

The window at a glance
----------------------

.. figure:: /img/window.png
   :alt: The window with a recording open, its parts numbered

   The window with a recording open.

1. **Correct**, the one button that does everything (next chapter). Under it, what deflutter is
   working on and the result of the last correction.
2. **Reference tone**: the tones deflutter follows.
3. **What to correct**: the stretches of the recording that get corrected.
4. **Listen and export**.
5. The **toolbar**: the four tools (select, pencil, grab, zoom), undo and redo, the grid, the
   switches of the plots.
6. The **selection bar**: what can be done to the time range you selected.
7. The **spectrogram**: time runs left to right, pitch bottom to top, loud is bright. The two
   wobbly lines at the top are the tones this tape was recorded with.
8. The **deviation plot**: the speed error over time, once it has been measured.
9. The **status bar**: the position of the mouse, messages, and the progress of long operations.

Under the three sections of the panel, :guilabel:`Advanced settings` holds every setting. You will
rarely need them: they are chosen automatically for each file.

:kbd:`F1` opens a quick guide inside the window.
