import tkinter as tk
from tkinter import ttk, filedialog, messagebox
import threading
import random
import os
from pathlib import Path
from tkinterdnd2 import TkinterDnD, DND_FILES

_IMAGE_EXTS = {'.jpg', '.jpeg', '.png', '.bmp', '.gif', '.webp', '.tiff', '.tif'}

_MUSIC_DIR = Path.home() / "Music"
_PICTURES_DIR = Path.home() / "Pictures"

from moviepy.editor import AudioFileClip
from video_maker import VideoMaker

RECOMMENDED_SEC = 10  # 권장 이미지당 표시 시간 (초)


def _fmt_duration(seconds: float) -> str:
    m, s = divmod(int(seconds), 60)
    h, m = divmod(m, 60)
    if h:
        return f"{h}:{m:02d}:{s:02d}"
    return f"{m}:{s:02d}"


class MuxlyApp:
    MIN_IMAGE_TIME_DEFAULT = 5

    def __init__(self):
        self.root = TkinterDnD.Tk()
        self.root.title("Muxly - Music + Images to Video")
        self.root.geometry("820x680")
        self.root.minsize(700, 560)

        self.music_file = tk.StringVar()
        self.output_file = tk.StringVar()
        self.min_time = tk.IntVar(value=self.MIN_IMAGE_TIME_DEFAULT)
        self.image_files = []
        self.audio_duration: float | None = None
        self.is_generating = False

        self._build_ui()
        self._center_window()

        # min_time 변경 시 분석 정보 갱신
        self.min_time.trace_add("write", lambda *_: self._refresh_analysis())

    def _center_window(self):
        self.root.update_idletasks()
        w = self.root.winfo_width()
        h = self.root.winfo_height()
        x = (self.root.winfo_screenwidth() - w) // 2
        y = (self.root.winfo_screenheight() - h) // 2
        self.root.geometry(f"{w}x{h}+{x}+{y}")

    def _build_ui(self):
        main = ttk.Frame(self.root, padding=12)
        main.pack(fill=tk.BOTH, expand=True)

        # --- Music Section ---
        music_frame = ttk.LabelFrame(main, text="Music File", padding=8)
        music_frame.pack(fill=tk.X, pady=(0, 6))

        top_row = ttk.Frame(music_frame)
        top_row.pack(fill=tk.X)
        ttk.Button(top_row, text="Select Music File", command=self._select_music).pack(side=tk.LEFT)
        self._music_label = ttk.Label(top_row, text="No file selected", foreground="gray")
        self._music_label.pack(side=tk.LEFT, padx=8)

        self._analysis_label = ttk.Label(music_frame, text="", foreground="gray")
        self._analysis_label.pack(anchor=tk.W, pady=(4, 0))

        # --- Images Section ---
        images_frame = ttk.LabelFrame(main, text="Images (in playback order)", padding=8)
        images_frame.pack(fill=tk.BOTH, expand=True, pady=(0, 6))

        btn_row = ttk.Frame(images_frame)
        btn_row.pack(fill=tk.X, pady=(0, 6))
        ttk.Button(btn_row, text="Add Images", command=self._add_images).pack(side=tk.LEFT)
        ttk.Button(btn_row, text="Remove Selected", command=self._remove_images).pack(side=tk.LEFT, padx=(4, 0))
        ttk.Button(btn_row, text="Move Up", command=self._move_up).pack(side=tk.LEFT, padx=(4, 0))
        ttk.Button(btn_row, text="Move Down", command=self._move_down).pack(side=tk.LEFT, padx=(4, 0))
        ttk.Button(btn_row, text="Shuffle", command=self._shuffle_images).pack(side=tk.LEFT, padx=(4, 0))
        ttk.Button(btn_row, text="Remove Excess", command=self._remove_excess_images).pack(side=tk.LEFT, padx=(4, 0))
        ttk.Button(btn_row, text="Clear All", command=self._clear_images).pack(side=tk.RIGHT)

        list_frame = ttk.Frame(images_frame)
        list_frame.pack(fill=tk.BOTH, expand=True)

        scrollbar = ttk.Scrollbar(list_frame, orient=tk.VERTICAL)
        self.image_listbox = tk.Listbox(
            list_frame,
            selectmode=tk.EXTENDED,
            yscrollcommand=scrollbar.set,
            height=10,
            activestyle="dotbox",
        )
        scrollbar.config(command=self.image_listbox.yview)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        self.image_listbox.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        self.image_listbox.drop_target_register(DND_FILES)
        self.image_listbox.dnd_bind('<<Drop>>', self._on_image_drop)

        self.image_count_label = ttk.Label(images_frame, text="0 images selected", foreground="gray")
        self.image_count_label.pack(anchor=tk.W, pady=(4, 0))

        # --- Settings Section ---
        settings_frame = ttk.LabelFrame(main, text="Settings", padding=8)
        settings_frame.pack(fill=tk.X, pady=(0, 6))

        ttk.Label(settings_frame, text="Minimum display time per image (seconds):").pack(side=tk.LEFT)
        ttk.Spinbox(
            settings_frame, from_=1, to=300, textvariable=self.min_time, width=5
        ).pack(side=tk.LEFT, padx=(8, 16))
        ttk.Label(settings_frame, text="Output: 1920×1080 30fps H.264/AAC", foreground="gray").pack(side=tk.LEFT)

        # --- Output Section ---
        output_frame = ttk.LabelFrame(main, text="Output File", padding=8)
        output_frame.pack(fill=tk.X, pady=(0, 6))

        ttk.Button(output_frame, text="Select Output Path", command=self._select_output).pack(side=tk.LEFT)
        self._output_label = ttk.Label(output_frame, text="No path selected", foreground="gray")
        self._output_label.pack(side=tk.LEFT, padx=8)

        # --- Generate Section ---
        gen_frame = ttk.Frame(main)
        gen_frame.pack(fill=tk.X)

        self.generate_btn = ttk.Button(gen_frame, text="Generate Video", command=self._generate_video)
        self.generate_btn.pack(side=tk.LEFT)

        self.progress_var = tk.DoubleVar()
        self.progress_bar = ttk.Progressbar(
            gen_frame, variable=self.progress_var, maximum=100, length=200, mode="determinate"
        )
        self.progress_bar.pack(side=tk.LEFT, padx=(12, 0), fill=tk.X, expand=True)

        # 인코딩 전용 프로그레스 바
        enc_frame = ttk.Frame(main)
        enc_frame.pack(fill=tk.X, pady=(4, 0))
        ttk.Label(enc_frame, text="Encoding:").pack(side=tk.LEFT)
        self.encode_progress_var = tk.DoubleVar()
        self.encode_progress_bar = ttk.Progressbar(
            enc_frame, variable=self.encode_progress_var, maximum=100, mode="determinate"
        )
        self.encode_progress_bar.pack(side=tk.LEFT, padx=(8, 0), fill=tk.X, expand=True)
        self.encode_pct_label = ttk.Label(enc_frame, text="", width=5, anchor=tk.E)
        self.encode_pct_label.pack(side=tk.LEFT, padx=(4, 0))

        self.status_label = ttk.Label(main, text="Ready.", foreground="gray")
        self.status_label.pack(anchor=tk.W, pady=(6, 0))

    # --- Music analysis ---

    def _select_music(self):
        path = filedialog.askopenfilename(
            title="Select Music File",
            initialdir=_MUSIC_DIR if _MUSIC_DIR.exists() else Path.home(),
            filetypes=[
                ("Audio files", "*.mp3 *.wav *.flac *.aac *.ogg *.m4a *.wma *.opus"),
                ("All files", "*.*"),
            ],
        )
        if not path:
            return
        self.music_file.set(path)
        self._music_label.config(text=os.path.basename(path), foreground="black")
        self.audio_duration = None
        self._analysis_label.config(text="Analyzing...", foreground="gray")
        threading.Thread(target=self._analyze_music, args=(path,), daemon=True).start()

    def _analyze_music(self, path: str):
        try:
            clip = AudioFileClip(path)
            duration = clip.duration
            clip.close()
            self.root.after(0, self._on_music_analyzed, duration)
        except Exception as e:
            self.root.after(0, self._analysis_label.config, {"text": f"Could not read audio: {e}", "foreground": "red"})

    def _on_music_analyzed(self, duration: float):
        self.audio_duration = duration
        self._refresh_analysis()

    def _refresh_analysis(self):
        if self.audio_duration is None:
            return
        dur = self.audio_duration
        try:
            min_t = max(1, int(self.min_time.get()))
        except (ValueError, tk.TclError):
            min_t = self.MIN_IMAGE_TIME_DEFAULT

        min_images = max(1, int(dur / min_t))          # 최소 이미지 수 (min_t초 기준)
        rec_images = max(1, int(dur / RECOMMENDED_SEC))  # 권장 이미지 수 (10초 기준)

        text = (
            f"재생 시간: {_fmt_duration(dur)}"
            f"   |   최대 이미지: {min_images}장 ({min_t}초/장)"
            f"   |   권장 이미지: {rec_images}장 ({RECOMMENDED_SEC}초/장)"
        )
        self._analysis_label.config(text=text, foreground="#1a6e1a")
        self._update_count()

    # --- Image list management ---

    def _on_image_drop(self, event):
        paths = self.root.tk.splitlist(event.data)
        added = 0
        for path in paths:
            if os.path.splitext(path)[1].lower() in _IMAGE_EXTS and path not in self.image_files:
                self.image_files.append(path)
                self.image_listbox.insert(tk.END, os.path.basename(path))
                added += 1
        if added:
            self._update_count()

    def _add_images(self):
        paths = filedialog.askopenfilenames(
            title="Select Image Files",
            initialdir=_PICTURES_DIR if _PICTURES_DIR.exists() else Path.home(),
            filetypes=[
                ("Image files", "*.jpg *.jpeg *.png *.bmp *.gif *.webp *.tiff *.tif"),
                ("All files", "*.*"),
            ],
        )
        for path in paths:
            if path not in self.image_files:
                self.image_files.append(path)
                self.image_listbox.insert(tk.END, os.path.basename(path))
        self._update_count()

    def _remove_images(self):
        selected = list(self.image_listbox.curselection())
        for i in reversed(selected):
            self.image_listbox.delete(i)
            self.image_files.pop(i)
        self._update_count()

    def _move_up(self):
        selected = list(self.image_listbox.curselection())
        if not selected or selected[0] == 0:
            return
        for i in selected:
            if i == 0:
                continue
            self.image_files[i - 1], self.image_files[i] = self.image_files[i], self.image_files[i - 1]
            prev = self.image_listbox.get(i - 1)
            cur = self.image_listbox.get(i)
            self.image_listbox.delete(i - 1, i)
            self.image_listbox.insert(i - 1, cur)
            self.image_listbox.insert(i, prev)
            self.image_listbox.selection_set(i - 1)

    def _move_down(self):
        selected = list(self.image_listbox.curselection())
        if not selected or selected[-1] == len(self.image_files) - 1:
            return
        for i in reversed(selected):
            if i == len(self.image_files) - 1:
                continue
            self.image_files[i], self.image_files[i + 1] = self.image_files[i + 1], self.image_files[i]
            cur = self.image_listbox.get(i)
            nxt = self.image_listbox.get(i + 1)
            self.image_listbox.delete(i, i + 1)
            self.image_listbox.insert(i, nxt)
            self.image_listbox.insert(i + 1, cur)
            self.image_listbox.selection_set(i + 1)

    def _remove_excess_images(self):
        if self.audio_duration is None:
            messagebox.showinfo("No Music", "음악 파일을 먼저 선택해 주세요.")
            return
        rec = max(1, int(self.audio_duration / RECOMMENDED_SEC))
        current = len(self.image_files)
        if current <= rec:
            messagebox.showinfo("적정 수량", f"현재 이미지 수({current}장)가 권장 수({rec}장) 이하입니다.")
            return
        remove_count = current - rec
        del self.image_files[rec:]
        for _ in range(remove_count):
            self.image_listbox.delete(tk.END)
        self._update_count()

    def _shuffle_images(self):
        if len(self.image_files) < 2:
            return
        random.shuffle(self.image_files)
        self.image_listbox.delete(0, tk.END)
        for path in self.image_files:
            self.image_listbox.insert(tk.END, os.path.basename(path))
        self._update_count()

    def _clear_images(self):
        self.image_files.clear()
        self.image_listbox.delete(0, tk.END)
        self._update_count()

    def _update_count(self):
        n = len(self.image_files)
        if n == 0:
            self.image_count_label.config(text="0 images selected", foreground="gray")
            return

        base = f"{n}장 선택됨"

        if self.audio_duration is not None:
            per_image = self.audio_duration / n
            try:
                min_t = max(1, int(self.min_time.get()))
            except (ValueError, tk.TclError):
                min_t = self.MIN_IMAGE_TIME_DEFAULT

            color = "black"
            if per_image < min_t:
                hint = f"  ⚠ 이미지당 {per_image:.1f}초 — 최소({min_t}초) 미달, 이미지를 줄이거나 최소 시간을 낮춰 주세요"
                color = "#b85c00"
            elif per_image <= RECOMMENDED_SEC:
                hint = f"  → 이미지당 {per_image:.1f}초 (권장 범위)"
                color = "#1a6e1a"
            else:
                hint = f"  → 이미지당 {per_image:.1f}초"

            self.image_count_label.config(text=base + hint, foreground=color)
        else:
            self.image_count_label.config(text=base, foreground="black")

    # --- Output / Generate ---

    def _select_output(self):
        path = filedialog.asksaveasfilename(
            title="Save Video As",
            defaultextension=".mp4",
            filetypes=[("MP4 Video", "*.mp4"), ("All files", "*.*")],
        )
        if path:
            self.output_file.set(path)
            self._output_label.config(text=path, foreground="black")

    def _generate_video(self):
        if self.is_generating:
            return
        if not self.music_file.get():
            messagebox.showerror("Missing Input", "Please select a music file.")
            return
        if not self.image_files:
            messagebox.showerror("Missing Input", "Please add at least one image.")
            return
        if not self.output_file.get():
            messagebox.showerror("Missing Input", "Please select an output file path.")
            return
        try:
            min_t = int(self.min_time.get())
            if min_t < 1:
                raise ValueError
        except (ValueError, tk.TclError):
            messagebox.showerror("Invalid Setting", "Minimum display time must be a positive integer.")
            return

        self.is_generating = True
        self.generate_btn.config(state=tk.DISABLED)
        self.progress_var.set(0)
        self.progress_bar.config(mode="determinate")
        self.encode_progress_var.set(0)
        self.encode_pct_label.config(text="")
        self._set_status("Starting...", "blue")
        threading.Thread(target=self._generate_thread, daemon=True).start()

    def _generate_thread(self):
        try:
            maker = VideoMaker(
                music_file=self.music_file.get(),
                image_files=self.image_files.copy(),
                output_file=self.output_file.get(),
                min_image_time=int(self.min_time.get()),
                progress_callback=lambda v: self.root.after(0, self.progress_var.set, v),
                encode_progress_callback=lambda v: self.root.after(0, self._set_encode_progress, v),
                status_callback=lambda m: self.root.after(0, self._set_status, m, "blue"),
                warning_callback=lambda m: self.root.after(0, self._show_warning, m),
            )
            maker.generate()
            self.root.after(0, self._on_done, True, None)
        except Exception as e:
            self.root.after(0, self._on_done, False, str(e))

    def _set_encode_progress(self, value: float):
        self.encode_progress_var.set(value)
        self.encode_pct_label.config(text=f"{int(value)}%")

    def _show_warning(self, msg):
        messagebox.showwarning("Warning", msg)

    def _set_status(self, msg, color="gray"):
        self.status_label.config(text=msg, foreground=color)

    def _on_done(self, success, error):
        self.is_generating = False
        self.generate_btn.config(state=tk.NORMAL)
        if success:
            self.progress_var.set(100)
            self._set_status("Video created successfully!", "green")
            messagebox.showinfo("Done", f"Video saved to:\n{self.output_file.get()}")
        else:
            self.progress_var.set(0)
            self._set_status(f"Error: {error}", "red")
            messagebox.showerror("Error", f"Failed to generate video:\n{error}")

    def run(self):
        self.root.mainloop()
