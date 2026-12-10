Projects and files
==================

Audio files
-----------

Reading
    WAV, FLAC, AIFF, Ogg Vorbis, Opus and MP3; mono, stereo or multichannel; any sample rate. The
    file is read once into memory and never written to.

Writing
    :guilabel:`Export…` writes WAV or FLAC, by the extension of the name you give, at 16 or 24 bit,
    or 32-bit float (WAV only). Sample rate and channels are those of the source. The file is
    reopened and its length, rate and channels are checked against the preview. The suggested name
    is that of the source with ``_deflutter`` added.

Stereo and multichannel
    The speed is measured on the sum of the channels and the same correction is applied to all of
    them, keeping the phase relations between channels: the stereo image is preserved.

Projects
--------

Opening an audio file creates a project. It holds the path of the file and everything you did: the
reference tones, the stretches, what was drawn by hand, the selection, the guides, the settings,
and the exports made. It is saved at every change; there is no *Save* command.

- :menuselection:`File --> Recent projects` (:kbd:`Ctrl+Shift+O`) lists them.
- A project remembers the file by its path and by a fingerprint of its content. If the file was
  moved, deflutter asks for it; if its content changed, it says so and measures again.
- :guilabel:`Remove from list` deletes the project, not the audio file.

Where things are kept
---------------------

.. list-table::
   :header-rows: 1
   :widths: 20 80

   * - System
     - Folder
   * - Linux
     - ``~/.local/share/deflutter``
   * - macOS
     - ``~/Library/Application Support/deflutter``
   * - Windows
     - ``%APPDATA%\deflutter``

The folder holds a small database (the projects) and a ``cache`` folder with the measurements and
the rendered previews. The cache makes reopening quick and can take several gigabytes with long
files. Deleting it is safe: what is needed is computed again.

Command line
------------

``deflutter recording.wav``
    Starts the app with a new project on that file.

``deflutter --smoke-test``
    Builds the window without showing it, runs a small correction and exits: a check that an
    installation works.
