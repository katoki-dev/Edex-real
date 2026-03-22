#!/usr/bin/env python3
"""
eDEX-REAL — A realistic eDEX-UI desktop for Ubuntu/Linux.

Boot sequence:
  GRUB screen → Ubuntu boot splash → GDM login → eDEX desktop

Run:
  python3 edex_real.py
"""

import gi
import os
import sys

gi.require_version("Gtk", "3.0")
from gi.repository import Gtk, GLib, Gdk, Gio

# Ensure src/ is importable
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from src.boot.grub   import GrubScreen
from src.boot.splash import SplashScreen
from src.boot.login  import LoginScreen
from src.desktop_window import DesktopWindow


APP_ID = "dev.katoki.EdexReal"
_CSS_PATH = os.path.join(os.path.dirname(__file__), "src", "styles.css")


def _load_css():
    provider = Gtk.CssProvider()
    provider.load_from_path(_CSS_PATH)
    Gtk.StyleContext.add_provider_for_screen(
        Gdk.Screen.get_default(),
        provider,
        Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION,
    )


class EdexApplication(Gtk.Application):
    def __init__(self):
        super().__init__(
            application_id=APP_ID,
            flags=Gio.ApplicationFlags.FLAGS_NONE,
        )
        self._window: Gtk.Window | None = None

    # ── Application lifecycle ────────────────────────────────────────────────

    def do_activate(self):
        if self._window:
            self._window.present()
            return

        _load_css()

        self._window = Gtk.ApplicationWindow(application=self, title="eDEX-REAL")
        self._window.set_default_size(1280, 800)
        self._window.maximize()
        self._window.get_style_context().add_class("edex-window")

        # Connect delete-event
        self._window.connect("destroy", lambda *_: self.quit())

        # Use a GtkStack so screens can be swapped without re-parenting
        self._stack = Gtk.Stack()
        self._stack.set_transition_type(Gtk.StackTransitionType.CROSSFADE)
        self._stack.set_transition_duration(600)
        self._window.add(self._stack)

        self._show_grub()
        self._window.show_all()

    def _on_delete(self, *_):
        self.quit()
        return False

    # ── Screen transitions ───────────────────────────────────────────────────

    def _show_grub(self):
        grub = GrubScreen(on_boot_callback=self._on_grub_boot)
        self._stack.add_named(grub, "grub")
        self._stack.set_visible_child_name("grub")
        self._stack.show_all()
        # Give focus to the GRUB widget for keyboard events
        GLib.idle_add(grub.grab_focus)

    def _on_grub_boot(self, entry_name: str):
        """Called when the user selects a GRUB entry."""
        splash = SplashScreen(on_ready_callback=self._on_splash_done)
        self._stack.add_named(splash, "splash")
        self._stack.set_visible_child_name("splash")
        self._stack.show_all()

    def _on_splash_done(self):
        """Called when the boot splash finishes."""
        login = LoginScreen(on_login_callback=self._on_login)
        self._stack.add_named(login, "login")
        self._stack.set_visible_child_name("login")
        self._stack.show_all()

    def _on_login(self, username: str):
        """Called when the user successfully authenticates."""
        desktop = DesktopWindow()
        self._stack.add_named(desktop, "desktop")
        self._stack.set_visible_child_name("desktop")
        self._stack.show_all()

        # Clean up earlier screens to free memory
        GLib.timeout_add(1000, self._cleanup_boot_screens)

    def _cleanup_boot_screens(self):
        for name in ("grub", "splash", "login"):
            child = self._stack.get_child_by_name(name)
            if child:
                self._stack.remove(child)
        return False   # run once


def main():
    app = EdexApplication()
    sys.exit(app.run(sys.argv))


if __name__ == "__main__":
    main()
