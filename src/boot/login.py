"""
GDM-style Ubuntu login screen.

Shows a clock, user avatar, username/password fields and a login button.
"""

import gi
import os
import socket
import datetime

gi.require_version("Gtk", "3.0")
from gi.repository import Gtk, GLib, Gdk


# Default credentials accepted (demo mode – any non-empty password works)
_DEMO_USER = os.environ.get("USER", "user")


class LoginScreen(Gtk.Overlay):
    """Ubuntu GDM-style login screen."""

    def __init__(self, on_login_callback):
        super().__init__()
        self._on_login = on_login_callback
        self._build_ui()
        self._start_clock()

    # ── UI ─────────────────────────────────────────────────────────────────────

    def _build_ui(self):
        # Background
        bg = Gtk.Box()
        bg.get_style_context().add_class("login-root")
        bg.set_hexpand(True)
        bg.set_vexpand(True)
        self.add(bg)

        # Clock (top-centre)
        clock_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        clock_box.set_halign(Gtk.Align.CENTER)
        clock_box.set_valign(Gtk.Align.START)
        clock_box.set_margin_top(60)

        self._time_label = Gtk.Label()
        self._time_label.get_style_context().add_class("login-time")
        clock_box.pack_start(self._time_label, False, False, 0)

        self._date_label = Gtk.Label()
        self._date_label.get_style_context().add_class("login-date")
        clock_box.pack_start(self._date_label, False, False, 0)

        self.add_overlay(clock_box)

        # Login card (centre)
        card_outer = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        card_outer.set_halign(Gtk.Align.CENTER)
        card_outer.set_valign(Gtk.Align.CENTER)

        self._card = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=16)
        self._card.get_style_context().add_class("login-card")
        card_outer.pack_start(self._card, False, False, 0)
        self.add_overlay(card_outer)

        # Avatar
        avatar = Gtk.Label(label="👤")
        avatar.get_style_context().add_class("login-avatar")
        avatar.set_halign(Gtk.Align.CENTER)
        avatar.set_size_request(80, 80)
        self._card.pack_start(avatar, False, False, 0)

        # Username
        uname_lbl = Gtk.Label(label=_DEMO_USER)
        uname_lbl.get_style_context().add_class("login-username-label")
        uname_lbl.set_halign(Gtk.Align.CENTER)
        self._card.pack_start(uname_lbl, False, False, 0)

        # Hostname
        try:
            hostname = socket.gethostname()
        except Exception:
            hostname = "ubuntu"
        host_lbl = Gtk.Label(label=hostname)
        host_lbl.get_style_context().add_class("login-hostname-label")
        host_lbl.set_halign(Gtk.Align.CENTER)
        self._card.pack_start(host_lbl, False, False, 0)

        # Password entry
        self._pw_entry = Gtk.Entry()
        self._pw_entry.set_visibility(False)
        self._pw_entry.set_placeholder_text("Password")
        self._pw_entry.get_style_context().add_class("login-entry")
        self._pw_entry.set_size_request(240, -1)
        self._pw_entry.connect("activate", self._do_login)
        self._card.pack_start(self._pw_entry, False, False, 0)

        # Error label (hidden until needed)
        self._error_lbl = Gtk.Label(label="")
        self._error_lbl.get_style_context().add_class("login-error")
        self._error_lbl.set_halign(Gtk.Align.CENTER)
        self._card.pack_start(self._error_lbl, False, False, 0)

        # Login button row
        btn_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL)
        btn_row.set_halign(Gtk.Align.CENTER)

        login_btn = Gtk.Button(label="Sign In")
        login_btn.get_style_context().add_class("login-button")
        login_btn.connect("clicked", self._do_login)
        btn_row.pack_start(login_btn, False, False, 0)
        self._card.pack_start(btn_row, False, False, 0)

        # Focus password field
        GLib.idle_add(self._pw_entry.grab_focus)

    # ── Clock ─────────────────────────────────────────────────────────────────

    def _start_clock(self):
        self._update_clock()
        GLib.timeout_add(1000, self._update_clock)

    def _update_clock(self):
        now = datetime.datetime.now()
        self._time_label.set_text(now.strftime("%H:%M"))
        self._date_label.set_text(now.strftime("%A, %B %d").replace(" 0", " "))
        return True

    # ── Login logic ───────────────────────────────────────────────────────────

    def _do_login(self, *_args):
        pw = self._pw_entry.get_text()
        if not pw:
            self._shake_card()
            self._error_lbl.set_text("Please enter your password.")
            return
        # Demo: accept any non-empty password
        self._error_lbl.set_text("")
        self._on_login(_DEMO_USER)

    def _shake_card(self):
        """Simple horizontal shake animation on the card."""
        offsets = [8, -8, 6, -6, 4, -4, 0]
        idx = [0]

        def step():
            if idx[0] >= len(offsets):
                return False
            self._card.set_margin_start(max(0, offsets[idx[0]]))
            self._card.set_margin_end(max(0, -offsets[idx[0]]))
            idx[0] += 1
            return True

        GLib.timeout_add(40, step)
