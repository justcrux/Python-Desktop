#!/usr/bin/env python3
"""
Desktop Hub v0.1.1
- Analog clockface (live, smooth seconds)
- Notes space with autosave, open/save dialogs
- Simple light/dark theme
- Fullscreen toggle (F11), Esc to exit fullscreen
- Ctrl+S save, Ctrl+O open, Ctrl+N new
No external dependencies (tkinter only).
"""

import math
from datetime import datetime
from pathlib import Path
import tkinter as tk
from tkinter import ttk, filedialog, messagebox

APP_NAME = "Desktop Hub"
DEFAULT_NOTES_PATH = Path.cwd() / "notes.txt"
AUTOSAVE_EVERY_MS = 30_000  # 30 seconds


class ClockWidget(ttk.Frame):
    def __init__(self, master, **kwargs):
        super().__init__(master, **kwargs)
        self.canvas = tk.Canvas(self, highlightthickness=0)
        self.canvas.pack(fill=tk.BOTH, expand=True)
        self.bind("<Configure>", self._on_resize)
        self._running = True
        self._update_clock()

    def _on_resize(self, event):
        self._draw_face()

    def stop(self):
        self._running = False

    def _draw_face(self):
        c = self.canvas
        c.delete("all")
        w = c.winfo_width()
        h = c.winfo_height()
        size = min(w, h) - 10
        self.cx = w / 2
        self.cy = h / 2
        self.r = size / 2

        # Colors
        fg = self.winfo_toplevel().option_get('foreground', 'Foreground') or '#000'

        # Outer circle
        c.create_oval(self.cx - self.r, self.cy - self.r, self.cx + self.r, self.cy + self.r, width=2, outline=fg)

        # Tick marks
        for i in range(60):
            angle = math.radians(i * 6)
            inner = self.r * (0.90 if i % 5 == 0 else 0.96)
            x1 = self.cx + inner * math.sin(angle)
            y1 = self.cy - inner * math.cos(angle)
            x2 = self.cx + self.r * math.sin(angle)
            y2 = self.cy - self.r * math.cos(angle)
            width = 3 if i % 5 == 0 else 1
            c.create_line(x1, y1, x2, y2, width=width, fill=fg)

        # Numbers
        for hr in range(1, 13):
            angle = math.radians(hr * 30)
            r_num = self.r * 0.75
            x = self.cx + r_num * math.sin(angle)
            y = self.cy - r_num * math.cos(angle)
            c.create_text(x, y, text=str(hr), font=("Segoe UI", int(max(self.r * 0.12, 10)), "bold"), fill=fg)

        # Center hub
        c.create_oval(self.cx - 6, self.cy - 6, self.cx + 6, self.cy + 6, fill=fg, outline="")

    def _update_clock(self):
        if not hasattr(self, 'r') or self.r <= 0:
            self._draw_face()

        c = self.canvas
        c.delete("hands")
        now = datetime.now()
        hour = now.hour % 12
        minute = now.minute
        second = now.second + now.microsecond / 1_000_000

        # Angles
        angle_hour = math.radians((hour + minute / 60) * 30)
        angle_min = math.radians((minute + second / 60) * 6)
        angle_sec = math.radians(second * 6)

        # Lengths
        lh = self.r * 0.55
        lm = self.r * 0.72
        ls = self.r * 0.82

        def end(angle, length):
            return (self.cx + length * math.sin(angle), self.cy - length * math.cos(angle))

        hx, hy = end(angle_hour, lh)
        mx, my = end(angle_min, lm)
        sx, sy = end(angle_sec, ls)

        # Draw hands
        c.create_line(self.cx, self.cy, hx, hy, width=6, capstyle=tk.ROUND, tags="hands")
        c.create_line(self.cx, self.cy, mx, my, width=4, capstyle=tk.ROUND, tags="hands")
        c.create_line(self.cx, self.cy, sx, sy, width=2, capstyle=tk.ROUND, tags="hands", fill="red")

        # Digital time
        c.delete("digital")
        c.create_text(self.cx, self.cy + self.r * 0.55, text=now.strftime("%H:%M:%S"),
                      font=("Segoe UI", int(max(self.r * 0.10, 10))), tags="digital")

        if self._running:
            self.after(100, self._update_clock)


class NotesWidget(ttk.Frame):
    def __init__(self, master, on_modified_callback=None, **kwargs):
        super().__init__(master, **kwargs)
        self.on_modified_callback = on_modified_callback
        self._path = None

        # Toolbar
        toolbar = ttk.Frame(self)
        ttk.Button(toolbar, text="New", command=self.new_note).pack(side=tk.LEFT, padx=(0, 4))
        ttk.Button(toolbar, text="Open", command=self.open_note).pack(side=tk.LEFT, padx=4)
        ttk.Button(toolbar, text="Save", command=self.save_note).pack(side=tk.LEFT, padx=4)
        ttk.Button(toolbar, text="Save As", command=self.save_note_as).pack(side=tk.LEFT, padx=4)
        toolbar.pack(fill=tk.X, pady=(0, 2))

        # Text area with scrollbar
        self.text = tk.Text(self, wrap=tk.WORD, undo=True, maxundo=-1, autoseparators=True)
        self.scroll = ttk.Scrollbar(self, command=self.text.yview)
        self.text.configure(yscrollcommand=self.scroll.set)
        self.text.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        self.scroll.pack(side=tk.RIGHT, fill=tk.Y)

        # Modified tracking
        self.text.bind("<<Modified>>", self._on_modified)

        # Load default notes if present
        if DEFAULT_NOTES_PATH.exists():
            try:
                self.load_from_path(DEFAULT_NOTES_PATH)
            except Exception:
                pass

    @property
    def path(self):
        return self._path

    def _on_modified(self, event):
        self.text.edit_modified(False)
        if self.on_modified_callback:
            self.on_modified_callback()

    def new_note(self):
        if not self._maybe_save_changes():
            return
        self.text.delete("1.0", tk.END)
        self._path = None
        if self.on_modified_callback:
            self.on_modified_callback()

    def open_note(self):
        if not self._maybe_save_changes():
            return
        path = filedialog.askopenfilename(
            title="Open notes",
            filetypes=[("Text files", "*.txt"), ("All files", "*.*")],
        )
        if path:
            self.load_from_path(Path(path))

    def load_from_path(self, path: Path):
        content = path.read_text(encoding="utf-8")
        self.text.delete("1.0", tk.END)
        self.text.insert("1.0", content)
        self._path = Path(path)
        if self.on_modified_callback:
            self.on_modified_callback()

    def save_note(self):
        if self._path is None:
            return self.save_note_as()
        try:
            self._path.write_text(self.text.get("1.0", tk.END), encoding="utf-8")
        except Exception as e:
            messagebox.showerror("Save Failed", f"Could not save file:\n{e}")
            return False
        if self.on_modified_callback:
            self.on_modified_callback(saved=True)
        return True

    def save_note_as(self):
        path = filedialog.asksaveasfilename(
            title="Save notes as",
            defaultextension=".txt",
            filetypes=[("Text files", "*.txt"), ("All files", "*.*")],
        )
        if path:
            self._path = Path(path)
            return self.save_note()
        return False

    def autosave(self):
        target = self._path or DEFAULT_NOTES_PATH
        try:
            target.write_text(self.text.get("1.0", tk.END), encoding="utf-8")
        except Exception:
            pass

    def _maybe_save_changes(self):
        # Simple dirty check by comparing current content with file (or default)
        try:
            current = self.text.get("1.0", tk.END)
            baseline_path = self._path or DEFAULT_NOTES_PATH
            baseline = baseline_path.read_text(encoding="utf-8") if baseline_path.exists() else ""
            if current != baseline:
                res = messagebox.askyesnocancel("Save changes?", "Save changes to your note?")
                if res is None:
                    return False
                if res:
                    return self.save_note()
        except Exception:
            # If anything goes wrong, just proceed
            return True
        return True


class StatusBar(ttk.Frame):
    def __init__(self, master, **kwargs):
        super().__init__(master, **kwargs)
        self.label = ttk.Label(self, text="Ready")
        self.label.pack(side=tk.LEFT, padx=8)

    def set(self, text):
        self.label.config(text=text)
        self.label.update_idletasks()


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title(APP_NAME)
        self.geometry("1100x700")
        self.minsize(800, 500)

        # Theme defaults
        self._theme = "light"
        self.style = ttk.Style(self)

        # Layout FIRST so self.notes exists before menus/shortcuts
        paned = ttk.Panedwindow(self, orient=tk.HORIZONTAL)
        paned.pack(fill=tk.BOTH, expand=True, padx=8, pady=8)

        # Left: Clock
        left = ttk.Frame(paned)
        self.clock = ClockWidget(left)
        self.clock.pack(fill=tk.BOTH, expand=True)
        paned.add(left, weight=1)

        # Right: Notes
        right = ttk.Frame(paned)
        self.notes = NotesWidget(right, on_modified_callback=self._on_notes_modified)
        self.notes.pack(fill=tk.BOTH, expand=True)
        paned.add(right, weight=2)

        # Now theme + menu (self.notes exists)
        self._apply_theme(self._theme)
        self._build_menu()

        # Status bar
        self.status = StatusBar(self)
        self.status.pack(fill=tk.X, side=tk.BOTTOM)

        # Shortcuts
        self.bind_all("<Control-s>", lambda e: self.notes.save_note() or "break")
        self.bind_all("<Control-o>", lambda e: self.notes.open_note() or "break")
        self.bind_all("<Control-n>", lambda e: self.notes.new_note() or "break")
        self.bind_all("<F11>", self._toggle_fullscreen)
        self.bind_all("<Escape>", self._exit_fullscreen)

        # Autosave
        self._schedule_autosave()
        self._dirty = False
        self._update_title()

    # ===== UI plumbing =====
    def _build_menu(self):
        menubar = tk.Menu(self)

        file_menu = tk.Menu(menubar, tearoff=0)
        file_menu.add_command(label="New\tCtrl+N", command=self.notes.new_note)
        file_menu.add_command(label="Open...\tCtrl+O", command=self.notes.open_note)
        file_menu.add_separator()
        file_menu.add_command(label="Save\tCtrl+S", command=self.notes.save_note)
        file_menu.add_command(label="Save As...", command=self.notes.save_note_as)
        file_menu.add_separator()
        file_menu.add_command(label="Exit", command=self.destroy)
        menubar.add_cascade(label="File", menu=file_menu)

        view_menu = tk.Menu(menubar, tearoff=0)
        view_menu.add_command(label="Toggle Fullscreen\tF11", command=lambda: self._toggle_fullscreen(None))
        view_menu.add_separator()
        view_menu.add_command(label="Light Theme", command=lambda: self._apply_theme("light"))
        view_menu.add_command(label="Dark Theme", command=lambda: self._apply_theme("dark"))
        menubar.add_cascade(label="View", menu=view_menu)

        help_menu = tk.Menu(menubar, tearoff=0)
        help_menu.add_command(label="About", command=self._show_about)
        menubar.add_cascade(label="Help", menu=help_menu)

        self.config(menu=menubar)

    def _apply_theme(self, theme: str):
        self._theme = theme
        if theme == "dark":
            bg = "#121212"
            fg = "#EDEDED"
            panel = "#1E1E1E"
            accent = "#2F2F2F"
        else:
            bg = "#F5F6F8"
            fg = "#1F2937"
            panel = "#FFFFFF"
            accent = "#E5E7EB"

        self.style.theme_use("clam")
        self.style.configure(".", background=panel, foreground=fg, fieldbackground=panel)
        self.style.configure("TFrame", background=panel)
        self.style.configure("TLabel", background=panel, foreground=fg)
        self.style.configure("TButton", background=accent, foreground=fg, padding=6)
        self.style.map("TButton", background=[("active", accent)])

        # Window background
        self.configure(bg=bg)

        # Text widget colors (manually themed)
        if hasattr(self, "notes"):
            text_bg = "#0F172A" if theme == "dark" else "#FFFFFF"
            text_fg = "#E5E7EB" if theme == "dark" else "#111827"
            insert = "#93C5FD" if theme == "dark" else "#1F2937"
            select_bg = "#374151" if theme == "dark" else "#D1D5DB"
            self.notes.text.configure(
                background=text_bg,
                foreground=text_fg,
                insertbackground=insert,
                selectbackground=select_bg,
                relief=tk.FLAT,
                padx=12, pady=12,
                spacing1=4, spacing2=2, spacing3=4,
                font=("Segoe UI", 12)
            )
            self.notes.text.update_idletasks()

        # Force clock redraw to adapt outline
        if hasattr(self, "clock"):
            self.clock._draw_face()

    def _toggle_fullscreen(self, event):
        self.attributes("-fullscreen", not self.attributes("-fullscreen"))

    def _exit_fullscreen(self, event):
        if self.attributes("-fullscreen"):
            self.attributes("-fullscreen", False)

    def _show_about(self):
        msg = (
            f"{APP_NAME}\nA minimal desktop hub with a clock and notes.\n\n"
            "Shortcuts:\n"
            "  Ctrl+N New   Ctrl+O Open   Ctrl+S Save\n"
            "  F11 Fullscreen   Esc Exit Fullscreen\n\n"
            f"Autosaves every {AUTOSAVE_EVERY_MS//1000}s to notes.txt (in the app folder)."
        )
        messagebox.showinfo("About", msg)

    def _on_notes_modified(self, saved=False):
        self._dirty = not saved
        self._update_title()
        if saved:
            self.status.set("Saved")
        else:
            self.status.set("Modified")

    def _update_title(self):
        name = APP_NAME
        if getattr(self.notes, "path", None):
            name += f" – {self.notes.path.name}"
        if self._dirty:
            name += " *"
        self.title(name)

    def _schedule_autosave(self):
        self.after(AUTOSAVE_EVERY_MS, self._autosave_tick)

    def _autosave_tick(self):
        try:
            self.notes.autosave()
            self.status.set(f"Autosaved {datetime.now().strftime('%H:%M:%S')}")
        finally:
            self._schedule_autosave()


def main():
    app = App()
    app.mainloop()


if __name__ == "__main__":
    main()
