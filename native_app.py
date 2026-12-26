#!/usr/bin/env python3
"""Native Tk desktop interface for a local OpenAI Whisper CLI."""

from __future__ import annotations

import json
import os
import queue
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import tkinter as tk
from datetime import datetime
from pathlib import Path
from tkinter import filedialog, messagebox, ttk


MODELS = [
    "tiny", "tiny.en", "base", "base.en", "small", "small.en",
    "medium", "medium.en", "large-v1", "large-v2", "large-v3", "large", "turbo",
]
LANGUAGE_ROWS = [
    ("af", "Afrikaans"), ("sq", "Albanian"), ("am", "Amharic"),
    ("ar", "Arabic"), ("hy", "Armenian"), ("as", "Assamese"),
    ("az", "Azerbaijani"), ("ba", "Bashkir"), ("eu", "Basque"),
    ("be", "Belarusian"), ("bn", "Bengali"), ("bs", "Bosnian"),
    ("br", "Breton"), ("bg", "Bulgarian"), ("my", "Burmese"),
    ("yue", "Cantonese"), ("ca", "Catalan"), ("zh", "Chinese"),
    ("hr", "Croatian"), ("cs", "Czech"), ("da", "Danish"),
    ("nl", "Dutch"), ("en-GB", "English (United Kingdom) — British English"),
    ("en-US", "English (United States)"), ("et", "Estonian"),
    ("fo", "Faroese"), ("fi", "Finnish"), ("fr", "French"),
    ("gl", "Galician"), ("ka", "Georgian"), ("de", "German"),
    ("el", "Greek"), ("gu", "Gujarati"), ("ht", "Haitian Creole"),
    ("ha", "Hausa"), ("haw", "Hawaiian"), ("he", "Hebrew"),
    ("hi", "Hindi"), ("hu", "Hungarian"), ("is", "Icelandic"),
    ("id", "Indonesian"), ("it", "Italian"), ("ja", "Japanese"),
    ("jw", "Javanese"), ("kn", "Kannada"), ("kk", "Kazakh"),
    ("km", "Khmer"), ("ko", "Korean"), ("lo", "Lao"), ("la", "Latin"),
    ("lv", "Latvian"), ("ln", "Lingala"), ("lt", "Lithuanian"),
    ("lb", "Luxembourgish"), ("mk", "Macedonian"), ("mg", "Malagasy"),
    ("ms", "Malay"), ("ml", "Malayalam"), ("mt", "Maltese"),
    ("mi", "Maori"), ("mr", "Marathi"), ("mn", "Mongolian"),
    ("ne", "Nepali"), ("no", "Norwegian"), ("nn", "Norwegian Nynorsk"),
    ("oc", "Occitan"), ("ps", "Pashto"), ("fa", "Persian"),
    ("pl", "Polish"), ("pt", "Portuguese"), ("pa", "Punjabi"),
    ("ro", "Romanian"), ("ru", "Russian"), ("sa", "Sanskrit"),
    ("sr", "Serbian"), ("sn", "Shona"), ("sd", "Sindhi"),
    ("si", "Sinhala"), ("sk", "Slovak"), ("sl", "Slovenian"),
    ("so", "Somali"), ("es", "Spanish"), ("su", "Sundanese"),
    ("sw", "Swahili"), ("sv", "Swedish"), ("tl", "Tagalog"),
    ("tg", "Tajik"), ("ta", "Tamil"), ("tt", "Tatar"), ("te", "Telugu"),
    ("th", "Thai"), ("bo", "Tibetan"), ("tr", "Turkish"),
    ("tk", "Turkmen"), ("uk", "Ukrainian"), ("ur", "Urdu"),
    ("uz", "Uzbek"), ("vi", "Vietnamese"), ("cy", "Welsh"),
    ("yi", "Yiddish"), ("yo", "Yoruba"),
]
LANGUAGES = dict(LANGUAGE_ROWS)
LANGUAGE_BY_LABEL = {label: code for code, label in LANGUAGE_ROWS}
LANGUAGE_CHOICES = ["Auto-detect language"] + [label for _, label in LANGUAGE_ROWS]
STARTER_TRANSLATIONS = [("es", "Spanish"), ("fr", "French"), ("de", "German")]

BG = "#0c0d0e"
SURFACE = "#121415"
RAISED = "#191b1c"
SOFT = "#222526"
BORDER = "#303435"
TEXT = "#eef0f0"
MUTED = "#929899"
ACCENT = "#d6dada"
GREEN = "#9bb9a7"


def whisper_executable() -> str | None:
    configured = os.environ.get("WHISPER_EXECUTABLE")
    if configured:
        candidate = Path(configured).expanduser()
        return str(candidate) if candidate.is_file() and os.access(candidate, os.X_OK) else None
    preferred = Path.home() / "whisper-venv" / "bin" / "whisper"
    if preferred.is_file() and os.access(preferred, os.X_OK):
        return str(preferred)
    return shutil.which("whisper")


def format_elapsed(seconds: float) -> str:
    total = max(0, int(seconds))
    hours, remainder = divmod(total, 3600)
    minutes, seconds_part = divmod(remainder, 60)
    return f"{hours:02}:{minutes:02}:{seconds_part:02}" if hours else f"{minutes:02}:{seconds_part:02}"


class WhisperDesk(tk.Tk):
    def __init__(self) -> None:
        super().__init__()
        self.title("Whisper Desk")
        self.geometry("1260x820")
        self.minsize(960, 680)
        self.configure(background=BG)
        self.option_add("*Font", "TkDefaultFont 10")

        self.config_path = Path.home() / ".config" / "whisper-desk" / "workspace.json"
        self.config_path.parent.mkdir(parents=True, exist_ok=True)
        self.model = tk.StringVar(value="base")
        self.audio_language = tk.StringVar(value="English (United Kingdom) — British English")
        self.selected_language = tk.StringVar(value="")
        self.file_path: Path | None = None
        self.translations = {code: "" for code, _ in STARTER_TRANSLATIONS}
        self.translation_names = dict(STARTER_TRANSLATIONS)
        self.active_translation = "es"
        self.transcribe_started: float | None = None
        self.result_queue: queue.Queue[tuple[bool, str, str | None]] = queue.Queue()
        self.worker: threading.Thread | None = None
        self.whisper = whisper_executable()
        self.dnd_available = False

        self._configure_theme()
        self._load_state()
        self._build_ui()
        self._setup_drag_and_drop()
        self._refresh_translation_tabs()
        self._refresh_counts()
        if self.whisper:
            self.status.set(f"Local Whisper ready · {self.whisper}")
            self.status_label.configure(foreground=GREEN)
        else:
            self.status.set("Whisper CLI not found. Expected ~/whisper-venv/bin/whisper.")
            self.status_label.configure(foreground="#d6a19a")
            self.transcribe_button.configure(state="disabled")
        self.after(200, self._poll_transcription)
        self.protocol("WM_DELETE_WINDOW", self._on_close)

    def _configure_theme(self) -> None:
        style = ttk.Style(self)
        style.theme_use("clam")
        style.configure(".", background=BG, foreground=TEXT, fieldbackground=RAISED)
        style.configure("TFrame", background=BG)
        style.configure("Surface.TFrame", background=SURFACE)
        style.configure("Raised.TFrame", background=RAISED)
        style.configure("TLabel", background=BG, foreground=TEXT)
        style.configure("Muted.TLabel", background=BG, foreground=MUTED)
        style.configure("Surface.TLabel", background=SURFACE, foreground=TEXT)
        style.configure("SurfaceMuted.TLabel", background=SURFACE, foreground=MUTED)
        style.configure("Title.TLabel", background=BG, foreground=TEXT, font=("TkDefaultFont", 23, "bold"))
        style.configure("Eyebrow.TLabel", background=BG, foreground=MUTED, font=("TkDefaultFont", 9, "bold"))
        style.configure("TButton", background=SOFT, foreground=TEXT, bordercolor=BORDER, padding=(11, 7))
        style.map("TButton", background=[("active", "#303435"), ("disabled", "#222526")])
        style.configure("Primary.TButton", background=ACCENT, foreground="#141616", bordercolor=ACCENT, padding=(13, 8), font=("TkDefaultFont", 10, "bold"))
        style.map("Primary.TButton", background=[("active", "#ffffff"), ("disabled", "#555b5d")])
        style.configure("TCombobox", fieldbackground=RAISED, background=SOFT, foreground=TEXT, arrowcolor=TEXT, bordercolor=BORDER, padding=7)
        style.map("TCombobox", fieldbackground=[("readonly", RAISED)], foreground=[("readonly", TEXT)])
        style.configure("TLabelframe", background=SURFACE, foreground=MUTED, bordercolor=BORDER)
        style.configure("TLabelframe.Label", background=SURFACE, foreground=MUTED)
        style.configure("Vertical.TScrollbar", background=SOFT, troughcolor=SURFACE, bordercolor=SURFACE, arrowcolor=MUTED)
        style.configure("Treeview", background=SURFACE, fieldbackground=SURFACE, foreground=TEXT)

    def _build_ui(self) -> None:
        outer = ttk.Frame(self, padding=(32, 24, 32, 20))
        outer.pack(fill="both", expand=True)

        top = ttk.Frame(outer)
        top.pack(fill="x", pady=(0, 23))
        logo = tk.Label(top, text="W", width=2, height=1, bg=SOFT, fg=TEXT, font=("TkDefaultFont", 13, "bold"), relief="flat")
        logo.pack(side="left", padx=(0, 10))
        ttk.Label(top, text="WHISPER DESK", style="Eyebrow.TLabel").pack(side="left")
        self.status = tk.StringVar(value="Checking local Whisper…")
        self.status_label = ttk.Label(top, textvariable=self.status, style="Muted.TLabel")
        self.status_label.pack(side="right")

        title_row = ttk.Frame(outer)
        title_row.pack(fill="x", pady=(0, 22))
        title_col = ttk.Frame(title_row)
        title_col.pack(side="left", fill="x", expand=True)
        ttk.Label(title_col, text="Transcription desk", style="Title.TLabel").pack(anchor="w")
        ttk.Label(title_col, text="Turn audio into text. Private by design, processed on your computer.", style="Muted.TLabel").pack(anchor="w", pady=(6, 0))

        controls_border = tk.Frame(outer, bg=BORDER, padx=1, pady=1)
        controls_border.pack(fill="x", pady=(0, 18))
        controls = ttk.Frame(controls_border, style="Surface.TFrame", padding=(18, 15))
        controls.pack(fill="x")
        ttk.Label(controls, text="WHISPER MODEL", style="SurfaceMuted.TLabel", font=("TkDefaultFont", 8, "bold")).grid(row=0, column=0, sticky="w", padx=(0, 8))
        self.model_box = ttk.Combobox(controls, textvariable=self.model, values=MODELS, state="readonly", width=19)
        self.model_box.grid(row=1, column=0, sticky="ew", padx=(0, 24), pady=(7, 0))
        self.model_box.bind("<<ComboboxSelected>>", self._save_state)
        ttk.Label(controls, text="AUDIO LANGUAGE", style="SurfaceMuted.TLabel", font=("TkDefaultFont", 8, "bold")).grid(row=0, column=1, sticky="w", padx=(0, 8))
        self.audio_box = ttk.Combobox(controls, textvariable=self.audio_language, values=LANGUAGE_CHOICES, state="readonly", width=33)
        self.audio_box.grid(row=1, column=1, sticky="ew", padx=(0, 24), pady=(7, 0))
        self.audio_box.bind("<<ComboboxSelected>>", self._save_state)
        self.elapsed = tk.StringVar(value="00:00")
        ttk.Label(controls, text="ELAPSED TIME", style="SurfaceMuted.TLabel", font=("TkDefaultFont", 8, "bold")).grid(row=0, column=2, sticky="e")
        ttk.Label(controls, textvariable=self.elapsed, style="Surface.TLabel", font=("TkDefaultFont", 16, "bold")).grid(row=1, column=2, sticky="e", pady=(5, 0))
        controls.columnconfigure(0, weight=1)
        controls.columnconfigure(1, weight=2)

        work = ttk.Panedwindow(outer, orient="horizontal")
        work.pack(fill="both", expand=True)
        transcript_panel = ttk.Frame(work, style="Surface.TFrame", padding=18)
        translation_panel = ttk.Frame(work, style="Surface.TFrame", padding=18)
        work.add(transcript_panel, weight=3)
        work.add(translation_panel, weight=2)
        self._build_transcript_panel(transcript_panel)
        self._build_translation_panel(translation_panel)

        ttk.Label(
            outer,
            text="Choose a Whisper model; its weights download on first use. UK English maps to Whisper's English code.",
            style="Muted.TLabel",
        ).pack(anchor="w", pady=(12, 0))

    def _build_transcript_panel(self, parent: ttk.Frame) -> None:
        header = ttk.Frame(parent, style="Surface.TFrame")
        header.pack(fill="x", pady=(0, 16))
        ttk.Label(header, text="Transcript", style="Surface.TLabel", font=("TkDefaultFont", 14, "bold")).pack(side="left")
        ttk.Label(header, text="EDITABLE TEXT", style="SurfaceMuted.TLabel", font=("TkDefaultFont", 8, "bold")).pack(side="left", padx=(11, 0))

        self.audio_row = tk.Frame(parent, bg=RAISED, padx=14, pady=13, highlightthickness=1, highlightbackground=BORDER, highlightcolor="#787f80")
        self.audio_row.pack(fill="x", pady=(0, 11))
        self.audio_text = tk.Frame(self.audio_row, bg=RAISED)
        self.audio_text.pack(side="left", fill="x", expand=True)
        self.drop_icon = tk.Label(self.audio_text, text="↓", width=3, height=2, bg=SOFT, fg=ACCENT, font=("TkDefaultFont", 15, "bold"))
        self.drop_icon.pack(side="left", padx=(0, 12))
        self.audio_copy = tk.Frame(self.audio_text, bg=RAISED)
        self.audio_copy.pack(side="left", fill="x", expand=True)
        self.drop_title = tk.Label(self.audio_copy, text="Drop audio here", bg=RAISED, fg=TEXT, font=("TkDefaultFont", 10, "bold"), anchor="w")
        self.drop_title.pack(anchor="w")
        self.drop_note = tk.Label(self.audio_copy, text="or browse your files · MP3, WAV, M4A, FLAC", bg=RAISED, fg=MUTED, font=("TkDefaultFont", 9), anchor="w")
        self.drop_note.pack(anchor="w", pady=(3, 0))
        self.audio_name = tk.StringVar(value="No audio selected")
        self.audio_name_label = tk.Label(self.audio_copy, textvariable=self.audio_name, bg=RAISED, fg=MUTED, font=("TkDefaultFont", 9), anchor="w")
        ttk.Button(self.audio_row, text="Browse files", command=self._choose_audio).pack(side="right", padx=(12, 0))

        actions = ttk.Frame(parent, style="Surface.TFrame")
        actions.pack(fill="x", pady=(0, 11))
        self.transcribe_button = ttk.Button(actions, text="▶   Transcribe audio", style="Primary.TButton", command=self._start_transcription)
        self.transcribe_button.pack(side="left")
        self.progress = ttk.Progressbar(actions, mode="indeterminate", length=95)
        self.progress.pack(side="left", padx=(13, 0))
        self.copy_button = ttk.Button(actions, text="Copy", command=self._copy_transcript)
        self.copy_button.pack(side="right")

        text_border = tk.Frame(parent, bg=BORDER, padx=1, pady=1)
        text_border.pack(fill="both", expand=True)
        text_frame = tk.Frame(text_border, bg="#101213")
        text_frame.pack(fill="both", expand=True)
        self.transcript_text = tk.Text(
            text_frame, wrap="word", undo=True, bg="#101213", fg="#dfe2e2",
            insertbackground=TEXT, selectbackground="#424849", relief="flat",
            padx=12, pady=10, font=("TkDefaultFont", 11), highlightthickness=1,
            highlightbackground=BORDER, highlightcolor="#747b7c",
        )
        scroll = ttk.Scrollbar(text_frame, orient="vertical", command=self.transcript_text.yview)
        self.transcript_text.configure(yscrollcommand=scroll.set)
        self.transcript_text.pack(side="left", fill="both", expand=True)
        scroll.pack(side="right", fill="y")
        self.transcript_text.bind("<<Modified>>", self._transcript_changed)
        self.transcript_text.edit_modified(False)

        footer = ttk.Frame(parent, style="Surface.TFrame")
        footer.pack(fill="x", pady=(10, 0))
        self.counts = tk.StringVar(value="0 words · 0 characters")
        ttk.Label(footer, textvariable=self.counts, style="SurfaceMuted.TLabel").pack(side="left")
        ttk.Button(footer, text="Clear", command=self._clear_transcript).pack(side="right")

    def _build_translation_panel(self, parent: ttk.Frame) -> None:
        header = ttk.Frame(parent, style="Surface.TFrame")
        header.pack(fill="x", pady=(0, 10))
        ttk.Label(header, text="Translations", style="Surface.TLabel", font=("TkDefaultFont", 14, "bold")).pack(anchor="w")
        add_row = ttk.Frame(parent, style="Surface.TFrame")
        add_row.pack(fill="x", pady=(0, 10))
        self.translation_box = ttk.Combobox(add_row, textvariable=self.selected_language, values=[name for _, name in LANGUAGE_ROWS], state="readonly")
        self.translation_box.pack(side="left", fill="x", expand=True)
        self.translation_box.set("Choose language…")
        ttk.Button(add_row, text="Add", command=self._add_translation).pack(side="left", padx=(7, 0))

        body = tk.Frame(parent, bg=SURFACE)
        body.pack(fill="both", expand=True)
        rail_border = tk.Frame(body, bg=BORDER, padx=1, pady=1)
        rail_border.pack(side="left", fill="y", padx=(0, 10))
        self.language_rail = tk.Frame(rail_border, bg="#101213", width=118)
        self.language_rail.pack(fill="y")
        self.language_rail.pack_propagate(False)
        translation_border = tk.Frame(body, bg=BORDER, padx=1, pady=1)
        translation_border.pack(side="left", fill="both", expand=True)
        self.translation_text = tk.Text(
            translation_border, wrap="word", undo=True, bg="#101213", fg="#dfe2e2",
            insertbackground=TEXT, selectbackground="#424849", relief="flat",
            padx=10, pady=10, font=("TkDefaultFont", 10), highlightthickness=1,
            highlightbackground=BORDER, highlightcolor="#747b7c",
        )
        self.translation_text.pack(side="left", fill="both", expand=True)
        self.translation_text.bind("<<Modified>>", self._translation_changed)
        self.translation_text.edit_modified(False)
        self.translation_hint = tk.StringVar(value="")
        ttk.Label(parent, textvariable=self.translation_hint, style="SurfaceMuted.TLabel").pack(anchor="w", pady=(9, 0))

    def _setup_drag_and_drop(self) -> None:
        for pattern in ("/usr/lib/tkdnd*", "/usr/lib/*/tkdnd*"):
            for package_dir in Path("/").glob(pattern.lstrip("/")):
                if package_dir.is_dir():
                    self.tk.call("lappend", "auto_path", str(package_dir))
        try:
            self.tk.call("package", "require", "tkdnd")
            for widget in (self, self.audio_row, self.audio_text, self.audio_copy, self.drop_icon, self.drop_title, self.drop_note, self.audio_name_label):
                self.tk.call("tkdnd::drop_target", "register", widget._w, "DND_Files")
                callback = self.register(self._on_drop_data)
                self.tk.call("bind", widget._w, "<<Drop:DND_Files>>", f"{callback} %D")
                enter_callback = self.register(self._on_drag_enter)
                self.tk.call("bind", widget._w, "<<DragEnter:DND_Files>>", f"{enter_callback} %D")
                leave_callback = self.register(self._on_drag_leave)
                self.tk.call("bind", widget._w, "<<DragLeave:DND_Files>>", f"{leave_callback} %D")
            self.dnd_available = True
            self.drop_note.configure(text="Drop an audio file here · or browse your files")
        except tk.TclError:
            self.dnd_available = False
            self.drop_note.configure(text="Choose an audio file with Browse files")

    def _on_drag_enter(self, _data: str = "") -> str:
        self.audio_row.configure(highlightbackground="#c2c8c9", bg="#25292a")
        self.audio_text.configure(bg="#25292a")
        self.audio_copy.configure(bg="#25292a")
        self.drop_icon.configure(bg="#373c3d")
        self.drop_title.configure(bg="#25292a", text="Release to add audio")
        self.drop_note.configure(bg="#25292a")
        self.audio_name_label.configure(bg="#25292a")
        return "copy"

    def _on_drag_leave(self, _data: str = "") -> str:
        self._reset_dropzone_style()
        return "copy"

    def _on_drop_data(self, data: str) -> str:
        self._reset_dropzone_style()
        try:
            paths = self.tk.splitlist(data)
        except tk.TclError:
            paths = (data,)
        for raw_path in paths:
            path = Path(raw_path)
            if path.is_file() and path.suffix.lower() in {
                ".mp3", ".mp4", ".mpeg", ".mpga", ".m4a", ".wav",
                ".webm", ".ogg", ".oga", ".flac",
            }:
                self._set_audio_file(path)
                return "copy"
        self.status.set("Drop one supported audio file: MP3, WAV, M4A, OGG, FLAC, or WEBM.")
        self.status_label.configure(foreground="#d6a19a")
        return "copy"

    def _reset_dropzone_style(self) -> None:
        self.audio_row.configure(highlightbackground=BORDER, bg=RAISED)
        self.audio_text.configure(bg=RAISED)
        self.audio_copy.configure(bg=RAISED)
        self.drop_icon.configure(bg=SOFT)
        self.drop_title.configure(bg=RAISED, text="Drop audio here")
        self.drop_note.configure(bg=RAISED)
        self.audio_name_label.configure(bg=RAISED)

    def _choose_audio(self) -> None:
        path = filedialog.askopenfilename(
            title="Choose audio for Whisper",
            filetypes=[
                ("Audio and video", "*.mp3 *.mp4 *.mpeg *.mpga *.m4a *.wav *.webm *.ogg *.oga *.flac"),
                ("All files", "*"),
            ],
        )
        if not path:
            return
        self._set_audio_file(Path(path))

    def _set_audio_file(self, path: Path) -> None:
        if path.suffix.lower() not in {
            ".mp3", ".mp4", ".mpeg", ".mpga", ".m4a", ".wav",
            ".webm", ".ogg", ".oga", ".flac",
        }:
            self.status.set("Unsupported file type. Choose MP3, WAV, M4A, OGG, FLAC, or WEBM.")
            self.status_label.configure(foreground="#d6a19a")
            return
        try:
            file_size = path.stat().st_size
        except OSError as error:
            self.status.set(f"Could not read audio file: {error}")
            self.status_label.configure(foreground="#d6a19a")
            return
        if file_size > 512 * 1024 * 1024:
            self.status.set("Audio file is too large. Maximum size is 512 MB.")
            self.status_label.configure(foreground="#d6a19a")
            return
        self.file_path = path
        size_text = f"{file_size / (1024 * 1024):.1f} MB" if file_size >= 1024 * 1024 else f"{max(1, file_size // 1024)} KB"
        self.audio_name.set(f"{path.name} · {size_text}")
        self.audio_name_label.pack(anchor="w", pady=(5, 0))
        self.drop_title.configure(text="Audio ready")
        if self.whisper:
            self.status.set("Ready to transcribe locally.")
            self.status_label.configure(foreground=GREEN)
            self.transcribe_button.configure(state="normal")

    def _start_transcription(self) -> None:
        if self.worker and self.worker.is_alive():
            return
        if not self.file_path or not self.file_path.is_file():
            messagebox.showwarning("Choose audio", "Choose an audio file before starting transcription.", parent=self)
            return
        executable = whisper_executable()
        if not executable:
            messagebox.showerror("Whisper not found", "Install Whisper in ~/whisper-venv or set WHISPER_EXECUTABLE.", parent=self)
            return
        try:
            file_size = self.file_path.stat().st_size
        except OSError as error:
            messagebox.showerror("Could not read audio", str(error), parent=self)
            return
        if file_size > 512 * 1024 * 1024:
            messagebox.showerror("Audio is too large", "The maximum supported audio size is 512 MB.", parent=self)
            return
        self.whisper = executable
        self.transcribe_started = time.monotonic()
        self.transcribe_button.configure(state="disabled")
        self.progress.start(12)
        self.status.set(f"Transcribing with {self.model.get()}")
        self.status_label.configure(foreground=GREEN)
        selected_language = LANGUAGE_BY_LABEL.get(self.audio_language.get(), "")
        self.worker = threading.Thread(
            target=self._transcription_worker,
            args=(self.file_path, self.model.get(), selected_language, executable),
            daemon=True,
        )
        self.worker.start()

    def _transcription_worker(
        self,
        audio_path: Path,
        model: str,
        language: str,
        executable: str,
    ) -> None:
        is_british = language == "en-GB"
        if language in {"en-GB", "en-US"}:
            language = "en"

        try:
            output_dir = Path.home() / "Whisper-Output" / datetime.now().strftime("%Y%m%d-%H%M%S-%f")
            output_dir.mkdir(parents=True, exist_ok=True)
            command = [
                executable, str(audio_path),
                "--model", model, "--device", "cpu", "--fp16", "False",
                "--task", "transcribe", "--output_format", "txt",
                "--output_dir", str(output_dir), "--threads",
                str(max(1, min(4, os.cpu_count() or 1))),
            ]
            if language:
                command.extend(["--language", language])
            if is_british:
                command.extend(["--initial_prompt", "Use British English spelling and terminology."])
            result = subprocess.run(command, capture_output=True, text=True, check=False)
            if result.returncode:
                details = (result.stderr or result.stdout).strip()
                self.result_queue.put((False, details[-4000:] or "Whisper exited with an error.", None))
                return
            transcript_path = output_dir / f"{audio_path.stem}.txt"
            if not transcript_path.is_file():
                self.result_queue.put((False, "Whisper completed without producing a text transcript.", None))
                return
            transcript = transcript_path.read_text(encoding="utf-8")
            self.result_queue.put((True, transcript, str(transcript_path)))
        except Exception as error:
            self.result_queue.put((False, str(error), None))

    def _poll_transcription(self) -> None:
        if self.transcribe_started is not None:
            elapsed = time.monotonic() - self.transcribe_started
            self.elapsed.set(format_elapsed(elapsed))
            self.status.set(f"Transcribing with {self.model.get()}")
        try:
            success, result, output_path = self.result_queue.get_nowait()
        except queue.Empty:
            self.after(200, self._poll_transcription)
            return

        self.progress.stop()
        self.transcribe_started = None
        self.transcribe_button.configure(state="normal" if self.whisper else "disabled")
        if success:
            self.transcript_text.delete("1.0", "end")
            self.transcript_text.insert("1.0", result)
            self.transcript_text.edit_modified(False)
            self._refresh_counts()
            self._save_state()
            self.status.set(f"Transcription complete · saved to {output_path}")
            self.status_label.configure(foreground=GREEN)
        else:
            self.status.set("Transcription failed.")
            self.status_label.configure(foreground="#d6a19a")
            messagebox.showerror("Whisper transcription failed", result, parent=self)
        self.after(200, self._poll_transcription)

    def _transcript_changed(self, _event: tk.Event) -> None:
        if self.transcript_text.edit_modified():
            self.transcript_text.edit_modified(False)
            self._refresh_counts()
            self._save_state()

    def _translation_changed(self, _event: tk.Event) -> None:
        if self.translation_text.edit_modified():
            self.translation_text.edit_modified(False)
            self._save_active_translation()
            self._save_state()

    def _refresh_counts(self) -> None:
        text = self.transcript_text.get("1.0", "end-1c")
        words = len(text.split()) if text.strip() else 0
        self.counts.set(f"{words} words · {len(text)} characters")

    def _copy_transcript(self) -> None:
        text = self.transcript_text.get("1.0", "end-1c")
        if text:
            self.clipboard_clear()
            self.clipboard_append(text)
            self.status.set("Transcript copied to clipboard.")

    def _clear_transcript(self) -> None:
        self.transcript_text.delete("1.0", "end")
        self._refresh_counts()
        self._save_state()

    def _save_active_translation(self) -> None:
        if self.active_translation in self.translations:
            self.translations[self.active_translation] = self.translation_text.get("1.0", "end-1c")

    def _refresh_translation_tabs(self) -> None:
        for child in self.language_rail.winfo_children():
            child.destroy()
        for code, name in self.translation_names.items():
            selected = code == self.active_translation
            button = tk.Button(
                self.language_rail,
                text=f"{code[:2].upper()}   {name}",
                anchor="w",
                relief="flat",
                bd=0,
                padx=8,
                pady=9,
                bg=SOFT if selected else SURFACE,
                fg=TEXT if selected else MUTED,
                activebackground=SOFT,
                activeforeground=TEXT,
                command=lambda selected_code=code: self._select_translation(selected_code),
            )
            button.pack(fill="x", pady=2)
        self._select_translation(self.active_translation, save_previous=False)

    def _select_translation(self, code: str, save_previous: bool = True) -> None:
        if code not in self.translations:
            return
        if save_previous:
            self._save_active_translation()
        self.active_translation = code
        self.translation_text.delete("1.0", "end")
        self.translation_text.insert("1.0", self.translations.get(code, ""))
        self.translation_text.edit_modified(False)
        self.translation_hint.set(f"{self.translation_names.get(code, code)} · manual translation notes")
        if hasattr(self, "language_rail"):
            for child in self.language_rail.winfo_children():
                if isinstance(child, tk.Button):
                    child.configure(bg=SOFT if child.cget("text").startswith(code[:2].upper()) else SURFACE)
        self._save_state()

    def _add_translation(self) -> None:
        name = self.selected_language.get()
        code = LANGUAGE_BY_LABEL.get(name)
        if not code:
            return
        self._save_active_translation()
        if code not in self.translations:
            self.translations[code] = ""
            self.translation_names[code] = name
        self.active_translation = code
        self._refresh_translation_tabs()
        self._save_state()

    def _load_state(self) -> None:
        try:
            data = json.loads(self.config_path.read_text(encoding="utf-8"))
            if data.get("model") in MODELS:
                self.model.set(data["model"])
            if data.get("audio_language") in LANGUAGE_CHOICES:
                self.audio_language.set(data["audio_language"])
            text = data.get("transcript")
            if isinstance(text, str):
                self._saved_transcript = text
            if isinstance(data.get("translation_names"), dict) and isinstance(data.get("translations"), dict):
                for code, name in data["translation_names"].items():
                    if code in LANGUAGES or code in {"en-GB", "en-US"}:
                        if isinstance(name, str) and isinstance(data["translations"].get(code, ""), str):
                            self.translation_names[code] = name
                            self.translations[code] = data["translations"].get(code, "")
            if data.get("active_translation") in self.translations:
                self.active_translation = data["active_translation"]
        except FileNotFoundError:
            self._saved_transcript = ""
        except (OSError, ValueError, TypeError) as error:
            self._saved_transcript = ""
            print(f"Could not load saved workspace: {error}", file=sys.stderr)

    def _save_state(self, _event: tk.Event | None = None) -> None:
        if not hasattr(self, "transcript_text"):
            return
        self._save_active_translation()
        data = {
            "model": self.model.get(),
            "audio_language": self.audio_language.get(),
            "transcript": self.transcript_text.get("1.0", "end-1c"),
            "translations": self.translations,
            "translation_names": self.translation_names,
            "active_translation": self.active_translation,
        }
        try:
            self.config_path.parent.mkdir(parents=True, exist_ok=True)
            self.config_path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
        except OSError as error:
            self.status.set(f"Could not save workspace: {error}")
            self.status_label.configure(foreground="#d6a19a")

    def _on_close(self) -> None:
        self._save_state()
        self.destroy()


def main() -> None:
    app = WhisperDesk()
    if hasattr(app, "_saved_transcript") and app._saved_transcript:
        app.transcript_text.insert("1.0", app._saved_transcript)
        app.transcript_text.edit_modified(False)
        app._refresh_counts()
    app.mainloop()


if __name__ == "__main__":
    main()
