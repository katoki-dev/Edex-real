"""
Top GNOME Shell-style panel.

Contains: Activities button | app menu | [spacer] | clock | indicators
"""

import gi
import datetime
import socket

gi.require_version("Gtk", "3.0")
from gi.repository import Gtk, GLib


class TopPanel(Gtk.Box):
    """Horizontal top panel mimicking GNOME Shell."""

    def __init__(self, on_new_terminal=None):
        super().__init__(orientation=Gtk.Orientation.HORIZONTAL)
        self.get_style_context().add_class("top-panel")
        self.set_hexpand(True)
        self._on_new_terminal = on_new_terminal
        self._build_ui()
        self._start_clock()

    def _build_ui(self):
        # Activities
        act_btn = Gtk.Button(label="Activities")
        act_btn.get_style_context().add_class("panel-activities")
        act_btn.set_relief(Gtk.ReliefStyle.NONE)
        self.pack_start(act_btn, False, False, 0)

        # App name
        try:
            hostname = socket.gethostname()
        except Exception:
            hostname = "ubuntu"
        app_lbl = Gtk.Label(label=f"eDEX-REAL  [{hostname}]")
        app_lbl.get_style_context().add_class("panel-app-menu")
        self.pack_start(app_lbl, False, False, 8)

        # Spacer
        spacer = Gtk.Label()
        spacer.set_hexpand(True)
        self.pack_start(spacer, True, True, 0)

        # Clock
        self._clock_lbl = Gtk.Label()
        self._clock_lbl.get_style_context().add_class("panel-clock")
        self.pack_start(self._clock_lbl, False, False, 8)

        # Indicators
        for icon in ("🔊", "📶", "⚡", "👤"):
            ind = Gtk.Label(label=icon)
            ind.get_style_context().add_class("panel-indicator")
            self.pack_start(ind, False, False, 2)

    def _start_clock(self):
        self._update_clock()
        GLib.timeout_add(1000, self._update_clock)

    def _update_clock(self):
        now = datetime.datetime.now()
        self._clock_lbl.set_text(now.strftime("%a %b %d  %H:%M:%S").replace(" 0", " "))
        return True
