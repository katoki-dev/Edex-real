"""
File manager panel (right sidebar).

Uses Gtk.ListBox to show the contents of a directory with icons,
navigation, and stat info for the selected entry.
"""

import gi
import os
import stat
import datetime

gi.require_version("Gtk", "3.0")
from gi.repository import Gtk, GLib


def _icon(entry: os.DirEntry | None, is_dir: bool, is_link: bool,
          name: str) -> str:
    if is_link:
        return "🔗"
    if is_dir:
        return "📁"
    ext = os.path.splitext(name)[1].lower()
    icons = {
        ".py": "🐍", ".js": "📜", ".ts": "📜", ".sh": "⚙",
        ".txt": "📄", ".md": "📝", ".pdf": "📑",
        ".png": "🖼", ".jpg": "🖼", ".jpeg": "🖼", ".gif": "🖼",
        ".mp3": "🎵", ".wav": "🎵", ".flac": "🎵",
        ".mp4": "🎬", ".mkv": "🎬",
        ".zip": "🗜", ".tar": "🗜", ".gz": "🗜", ".bz2": "🗜",
        ".c": "📃", ".cpp": "📃", ".h": "📃",
        ".json": "📋", ".yaml": "📋", ".yml": "📋",
        ".html": "🌐", ".css": "🎨",
        ".so": "⚙", ".o": "⚙",
    }
    return icons.get(ext, "📄")


def _bytes_human(n: float) -> str:
    for unit in ("B", "KB", "MB", "GB"):
        if abs(n) < 1024:
            return f"{n:.1f} {unit}"
        n /= 1024
    return f"{n:.1f} TB"


class _FsRow(Gtk.ListBoxRow):
    def __init__(self, name: str, is_dir: bool, is_link: bool, full_path: str):
        super().__init__()
        self.name = name
        self.is_dir = is_dir
        self.is_link = is_link
        self.full_path = full_path

        self.get_style_context().add_class("fs-row")

        box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=6)
        box.set_margin_start(4)
        box.set_margin_end(4)

        icon_lbl = Gtk.Label(label=_icon(None, is_dir, is_link, name))
        icon_lbl.set_size_request(18, -1)
        box.pack_start(icon_lbl, False, False, 0)

        name_lbl = Gtk.Label(label=name)
        name_lbl.set_xalign(0)
        name_lbl.set_ellipsize(3)
        ctx = name_lbl.get_style_context()
        if is_link:
            ctx.add_class("fs-name-link")
        elif is_dir:
            ctx.add_class("fs-name-dir")
        else:
            ctx.add_class("fs-name-file")
        box.pack_start(name_lbl, True, True, 0)

        self.add(box)


class FileManagerPanel(Gtk.Box):
    """Directory browser + file info section."""

    def __init__(self):
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        self.get_style_context().add_class("side-panel-right")
        self._current_path = os.path.expanduser("~")
        self._selected_path: str | None = None

        self._build_ui()
        self._load_directory(self._current_path)

    # ── UI ─────────────────────────────────────────────────────────────────────

    def _build_ui(self):
        # Section title
        title = Gtk.Label(label="FILE SYSTEM")
        title.get_style_context().add_class("panel-section-title")
        title.set_xalign(0)
        self.pack_start(title, False, False, 0)

        # Path bar
        path_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=4)
        path_row.get_style_context().add_class("fs-path-bar")

        up_btn = Gtk.Button(label="↑")
        up_btn.get_style_context().add_class("fs-up-button")
        up_btn.set_relief(Gtk.ReliefStyle.NONE)
        up_btn.connect("clicked", self._go_up)
        path_row.pack_start(up_btn, False, False, 0)

        home_btn = Gtk.Button(label="~")
        home_btn.get_style_context().add_class("fs-up-button")
        home_btn.set_relief(Gtk.ReliefStyle.NONE)
        home_btn.connect("clicked", lambda _: self._load_directory(os.path.expanduser("~")))
        path_row.pack_start(home_btn, False, False, 0)

        self._path_label = Gtk.Label(label=self._current_path)
        self._path_label.get_style_context().add_class("kv-value")
        self._path_label.set_xalign(0)
        self._path_label.set_ellipsize(1)   # ELLIPSIZE_START
        path_row.pack_start(self._path_label, True, True, 0)

        self.pack_start(path_row, False, False, 2)

        # List
        scroll = Gtk.ScrolledWindow()
        scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        scroll.set_vexpand(True)

        self._listbox = Gtk.ListBox()
        self._listbox.get_style_context().add_class("fs-list")
        self._listbox.set_selection_mode(Gtk.SelectionMode.SINGLE)
        self._listbox.connect("row-activated", self._on_row_activated)
        self._listbox.connect("row-selected", self._on_row_selected)
        scroll.add(self._listbox)
        self.pack_start(scroll, True, True, 0)

        # File info section
        info_title = Gtk.Label(label="SELECTED")
        info_title.get_style_context().add_class("panel-section-title")
        info_title.set_xalign(0)
        self.pack_start(info_title, False, False, 0)

        self._info_grid = Gtk.Grid()
        self._info_grid.set_column_spacing(8)
        self._info_grid.set_row_spacing(2)
        self.pack_start(self._info_grid, False, False, 4)

    # ── Directory loading ──────────────────────────────────────────────────────

    def _load_directory(self, path: str):
        try:
            entries = list(os.scandir(path))
        except PermissionError:
            self._show_error("Permission denied")
            return
        except Exception as e:
            self._show_error(str(e))
            return

        self._current_path = path
        self._path_label.set_text(path)

        # Clear
        for child in self._listbox.get_children():
            self._listbox.remove(child)

        # Sort: dirs first, then files, both alphabetically
        entries.sort(key=lambda e: (not e.is_dir(follow_symlinks=False),
                                    e.name.lower()))

        # Parent dir row
        if path != "/":
            row = _FsRow("..", True, False, os.path.dirname(path))
            self._listbox.add(row)

        # Filter hidden (dot) files unless showing root
        show_hidden = path == "/"
        for entry in entries:
            if not show_hidden and entry.name.startswith("."):
                continue
            row = _FsRow(
                entry.name,
                entry.is_dir(follow_symlinks=False),
                entry.is_symlink(),
                entry.path,
            )
            self._listbox.add(row)

        self._listbox.show_all()
        self._clear_info()

    def _show_error(self, msg: str):
        for child in self._listbox.get_children():
            self._listbox.remove(child)
        err_row = Gtk.ListBoxRow()
        lbl = Gtk.Label(label=f"⚠ {msg}")
        lbl.get_style_context().add_class("login-error")
        err_row.add(lbl)
        self._listbox.add(err_row)
        self._listbox.show_all()

    # ── Events ─────────────────────────────────────────────────────────────────

    def _on_row_activated(self, _lb, row: _FsRow):
        if not isinstance(row, _FsRow):
            return
        if row.is_dir:
            self._load_directory(row.full_path)

    def _on_row_selected(self, _lb, row):
        if not isinstance(row, _FsRow):
            self._clear_info()
            return
        self._selected_path = row.full_path
        self._show_info(row)

    # ── Info panel ─────────────────────────────────────────────────────────────

    def _clear_info(self):
        for child in self._info_grid.get_children():
            self._info_grid.remove(child)

    def _show_info(self, row: _FsRow):
        self._clear_info()
        try:
            s = os.stat(row.full_path)
        except Exception:
            return

        rows = [
            ("Name",     row.name[:24]),
            ("Type",     "Directory" if row.is_dir else
                         ("Symlink" if row.is_link else "File")),
            ("Size",     _bytes_human(s.st_size) if not row.is_dir else "-"),
            ("Modified", datetime.datetime.fromtimestamp(s.st_mtime)
                         .strftime("%Y-%m-%d %H:%M")),
            ("Mode",     oct(stat.S_IMODE(s.st_mode))),
        ]
        for r, (k, v) in enumerate(rows):
            kl = Gtk.Label(label=k)
            kl.get_style_context().add_class("kv-key")
            kl.set_xalign(0)
            vl = Gtk.Label(label=str(v))
            vl.get_style_context().add_class("kv-value")
            vl.set_xalign(0)
            self._info_grid.attach(kl, 0, r, 1, 1)
            self._info_grid.attach(vl, 1, r, 1, 1)
        self._info_grid.show_all()

    def _go_up(self, *_):
        parent = os.path.dirname(self._current_path)
        if parent != self._current_path:
            self._load_directory(parent)
