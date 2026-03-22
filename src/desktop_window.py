"""
Main desktop window.

Assembles: top GNOME panel + left sysmon sidebar + VTE terminals
           + right file manager + status bar.
"""

import gi
gi.require_version("Gtk", "3.0")
from gi.repository import Gtk, GLib

from src.desktop.panel import TopPanel
from src.desktop.terminal import TerminalWidget
from src.desktop.sysmon import SysMonLeft, SysMonRight
from src.desktop.filemanager import FileManagerPanel


class DesktopWindow(Gtk.Box):
    """The full desktop layout shown after login."""

    def __init__(self):
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        self._build_ui()

    def _build_ui(self):
        # ── Top panel ─────────────────────────────────────────────────────────
        panel = TopPanel()
        self.pack_start(panel, False, False, 0)

        # ── Main content area ─────────────────────────────────────────────────
        # Outer paned: left sidebar | centre | right sidebar
        outer_paned = Gtk.Paned(orientation=Gtk.Orientation.HORIZONTAL)
        outer_paned.get_style_context().add_class("desktop-paned")
        outer_paned.set_hexpand(True)
        outer_paned.set_vexpand(True)
        self.pack_start(outer_paned, True, True, 0)

        # Left sysmon
        left = SysMonLeft()
        left.set_size_request(210, -1)
        outer_paned.pack1(left, False, False)

        # Centre + right paned
        right_paned = Gtk.Paned(orientation=Gtk.Orientation.HORIZONTAL)
        outer_paned.pack2(right_paned, True, False)

        # Terminal centre
        term_widget = TerminalWidget()
        term_widget.set_hexpand(True)
        term_widget.set_vexpand(True)
        right_paned.pack1(term_widget, True, False)

        # Right column: sysmon-right + file manager stacked vertically
        right_col = Gtk.Paned(orientation=Gtk.Orientation.VERTICAL)
        right_col.set_size_request(240, -1)
        right_paned.pack2(right_col, False, False)

        fm = FileManagerPanel()
        fm.set_vexpand(True)
        right_col.pack1(fm, True, False)

        sysmon_right = SysMonRight()
        sysmon_right.set_size_request(-1, 180)
        right_col.pack2(sysmon_right, False, False)

        # ── Status bar ────────────────────────────────────────────────────────
        statusbar = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL)
        statusbar.get_style_context().add_class("statusbar")

        hints = [
            ("Ctrl+Tab", "Next terminal"),
            ("Ctrl+Shift+N", "New terminal"),
            ("Ctrl+Shift+C", "Copy"),
            ("Ctrl+Shift+V", "Paste"),
        ]
        for key, desc in hints:
            kbd = Gtk.Label(label=f"[{key}] {desc}")
            kbd.get_style_context().add_class("kbd-hint")
            statusbar.pack_start(kbd, False, False, 12)

        sep = Gtk.Label(label="")
        sep.set_hexpand(True)
        statusbar.pack_start(sep, True, True, 0)

        self._status_lbl = Gtk.Label(label="READY")
        self._status_lbl.get_style_context().add_class("statusbar-ok")
        statusbar.pack_start(self._status_lbl, False, False, 12)

        self.pack_start(statusbar, False, False, 0)
