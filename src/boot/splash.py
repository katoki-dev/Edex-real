"""
Ubuntu boot splash screen.

Shows the Ubuntu purple background, logo text and animated progress dots —
matching the Plymouth boot splash on Ubuntu.
"""

import gi
gi.require_version("Gtk", "3.0")
from gi.repository import Gtk, GLib


# Number of dot stages in the animation
_DOT_COUNT = 5


class SplashScreen(Gtk.Box):
    """Animated Ubuntu boot splash (Plymouth-style)."""

    def __init__(self, on_ready_callback):
        super().__init__(orientation=Gtk.Orientation.VERTICAL)
        self.get_style_context().add_class("splash-root")
        self._on_ready = on_ready_callback
        self._dot_index = 0
        self._stage = 0            # 0 = booting, 1 = complete

        self._build_ui()
        self._start_animation()

    # ── UI ─────────────────────────────────────────────────────────────────────

    def _build_ui(self):
        self.set_hexpand(True)
        self.set_vexpand(True)

        center = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=16)
        center.set_halign(Gtk.Align.CENTER)
        center.set_valign(Gtk.Align.CENTER)
        self.pack_start(center, True, True, 0)

        # Ubuntu wordmark (text since we keep deps minimal)
        logo_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=0)
        logo_box.set_halign(Gtk.Align.CENTER)

        # Draw a simple SVG-circle-like Ubuntu logo via a label (●)
        circle = Gtk.Label(label="⬤")
        circle.get_style_context().add_class("splash-subtitle")
        circle.set_markup('<span foreground="#dd4814" font="36">⬤</span>')
        logo_box.pack_start(circle, False, False, 0)
        center.pack_start(logo_box, False, False, 0)

        title = Gtk.Label(label="ubuntu")
        title.get_style_context().add_class("splash-title")
        center.pack_start(title, False, False, 0)

        subtitle = Gtk.Label(label="24.04 LTS")
        subtitle.get_style_context().add_class("splash-subtitle")
        center.pack_start(subtitle, False, False, 0)

        # Dots row
        dots_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=8)
        dots_box.set_halign(Gtk.Align.CENTER)
        self._dot_labels = []
        for _ in range(_DOT_COUNT):
            lbl = Gtk.Label(label="●")
            lbl.get_style_context().add_class("splash-dot")
            dots_box.pack_start(lbl, False, False, 0)
            self._dot_labels.append(lbl)
        center.pack_start(dots_box, False, False, 24)

        # Status message
        self._status_label = Gtk.Label(label="Starting...")
        self._status_label.get_style_context().add_class("splash-subtitle")
        center.pack_start(self._status_label, False, False, 0)

    # ── Animation ─────────────────────────────────────────────────────────────

    BOOT_MESSAGES = [
        "Starting kernel...",
        "Loading initial ramdisk...",
        "Starting udev...",
        "Mounting filesystems...",
        "Starting network manager...",
        "Starting system services...",
        "Starting display server...",
        "Loading session...",
        "Welcome to Ubuntu!",
    ]

    def _start_animation(self):
        self._msg_index = 0
        self._dot_source = GLib.timeout_add(220, self._tick_dots)
        self._msg_source = GLib.timeout_add(500, self._tick_messages)

    def _tick_dots(self):
        for i, lbl in enumerate(self._dot_labels):
            ctx = lbl.get_style_context()
            ctx.remove_class("splash-dot-active")
            ctx.remove_class("splash-dot")
            if i == self._dot_index % _DOT_COUNT:
                ctx.add_class("splash-dot-active")
            else:
                ctx.add_class("splash-dot")
        self._dot_index += 1
        return True  # keep running

    def _tick_messages(self):
        if self._msg_index < len(self.BOOT_MESSAGES):
            self._status_label.set_text(self.BOOT_MESSAGES[self._msg_index])
            self._msg_index += 1
            return True
        # Done — stop animation and transition
        GLib.source_remove(self._dot_source)
        self._on_ready()
        return False
