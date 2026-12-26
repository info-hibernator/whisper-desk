Whisper Desk — native Linux desktop app
=======================================

Whisper Desk opens as a native desktop window; it does not launch a browser.
It uses Python's Tk GUI toolkit and your local OpenAI Whisper CLI. Audio is
transcribed on this computer.

Debian, Ubuntu, and Linux Mint installation
-------------------------------------------

Download `whisper-desk.deb` and open it with Software Manager, or install it:

       sudo apt install ~/Downloads/whisper-desk.deb

The package installs the native app, drag-and-drop support, and an
applications-menu launcher. It installs the system dependencies Python 3,
Tkinter, TkDND, and FFmpeg. It does not install or modify the Whisper virtual
environment.

No-sudo installation
--------------------

Download `whisper-desk-linux.run`, verify its SHA-256 with a trusted source,
then run:

       chmod u+x ~/Downloads/whisper-desk-linux.run
       ~/Downloads/whisper-desk-linux.run

This installs under `~/.local/share/whisper-desk` and creates a desktop-menu
launcher. Python Tkinter, the TkDND package, and FFmpeg must already be
installed for the full native experience.

Uninstall
---------

For the Debian package, run `uninstall-whisper-desk` in a terminal:

       uninstall-whisper-desk

It removes the app using apt and asks for your password if needed. For the
no-sudo user-local installation, run the same command; it asks for
confirmation and removes only the app and launcher. Both uninstall paths
preserve your transcripts, saved settings, Whisper virtual environment, and
downloaded model files.

Use
---

Launch **Whisper Desk** from the applications menu. Drag an audio file onto
the highlighted audio drop area (or use **Browse files**), choose a speech
model and audio language, then click **Transcribe audio**. Results
are saved in a timestamped folder under `~/Whisper-Output`. Transcripts and
translation notes are saved in `~/.config/whisper-desk/workspace.json`.

The model dropdown switches local Whisper speech-recognition models. Whisper
downloads model weights the first time you use each model. English-only
variants (`tiny.en`, `base.en`, `small.en`, `medium.en`) only work for English
audio. UK English maps to Whisper's `en` code; Whisper cannot distinguish UK
from US English. Translation tabs are for manual notes and do not auto-translate.

Whisper is detected at `~/whisper-venv/bin/whisper` or on PATH. You can override
the executable with `WHISPER_EXECUTABLE=/path/to/whisper`.

Privacy
-------

The desktop app does not open a local web server or browser. Audio is passed to
the local Whisper CLI and model weights may be downloaded by Whisper on first
use. No audio is uploaded to a remote transcription service by this app.
