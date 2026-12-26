# Whisper Desk

A native Linux desktop app for transcribing audio with your local OpenAI Whisper CLI. It opens in its own dark desktop window—not a browser—and processes audio on your computer.

## Download for Linux Mint, Ubuntu, or Debian

Open the [latest release](https://github.com/info-hibernator/whisper-desk/releases/latest) and download `whisper-desk.deb`. Open the downloaded file with Software Manager and install it. This upgrades an earlier `whisper-desk` package.

You can also install from a terminal:

```bash
sudo apt install "$HOME/Downloads/whisper-desk.deb"
```

The package installs Python Tkinter, TkDND, and FFmpeg system dependencies, plus an application-menu launcher. It does not install or modify your Whisper virtual environment.

## Use

Launch **Whisper Desk** from the applications menu. Choose a speech-recognition model and audio language, drag an audio file into the drop area (or use **Browse files**), then click **Transcribe audio**. British English is selected by default. Whisper maps UK English to its shared `en` language code; the app passes a British spelling prompt.

Model weights are downloaded by Whisper on first use. Transcripts are saved in timestamped folders under `~/Whisper-Output`. Workspace preferences and translation notes are saved in `~/.config/whisper-desk/workspace.json`. Translation tabs are for manual notes; they do not automatically translate.

Whisper is detected at `~/whisper-venv/bin/whisper` or on `PATH`. Override it by launching with `WHISPER_EXECUTABLE=/path/to/whisper`.

## Uninstall

Run this in a terminal:

```bash
uninstall-whisper-desk
```

The uninstaller removes the Debian app package. It preserves transcripts, saved workspace settings, the Whisper virtual environment, and downloaded model weights.

For the no-sudo user-local installer, the same command removes only the app and launcher after confirmation.

## Build from source

Requirements: Python 3, Tkinter, TkDND, FFmpeg, `dpkg-deb`, `zip`, and `tar`.

```bash
./package-linux.sh
```

## Privacy

Whisper Desk does not start a web server or open a browser. It invokes the local Whisper CLI with the selected audio file. Whisper may download model weights from its configured model host the first time a model is used; this app does not upload recordings to a remote transcription API.
