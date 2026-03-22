"""
GRUB bootloader screen.

Shows a realistic text-mode GRUB menu with countdown.
"""

import gi
gi.require_version("Gtk", "3.0")
from gi.repository import Gtk, GLib, Gdk


GRUB_ENTRIES = [
    "Ubuntu, with Linux 6.8.0-50-generic",
    "Ubuntu, with Linux 6.8.0-50-generic (recovery mode)",
    "Ubuntu, with Linux 6.8.0-45-generic",
    "UEFI Firmware Settings",
]

GRUB_HEADER = (
    "                          GNU GRUB  version 2.12\n"
    "\n"
    " ┌────────────────────────────────────────────────────────────────────────┐"
)
GRUB_FOOTER = (
    " └────────────────────────────────────────────────────────────────────────┘\n"
    "\n"
    "   Use the ↑ and ↓ keys to select which entry is highlighted.\n"
    "   Press enter to boot the selected OS."
)


class GrubScreen(Gtk.Box):
    """Text-mode GRUB bootloader UI."""

    def __init__(self, on_boot_callback):
        super().__init__(orientation=Gtk.Orientation.VERTICAL)
        self.get_style_context().add_class("grub-root")
        self._on_boot = on_boot_callback
        self._selected = 0
        self._countdown = 5

        self._build_ui()
        self._start_countdown()

    # ── UI construction ───────────────────────────────────────────────────────

    def _build_ui(self):
        self.set_hexpand(True)
        self.set_vexpand(True)

        # Outer centering box
        center = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        center.set_halign(Gtk.Align.CENTER)
        center.set_valign(Gtk.Align.CENTER)
        center.set_spacing(0)
        self.pack_start(center, True, True, 0)

        # Header
        hdr = Gtk.Label(label=GRUB_HEADER)
        hdr.get_style_context().add_class("grub-header")
        hdr.set_xalign(0)
        center.pack_start(hdr, False, False, 0)

        # Entries
        self._entry_labels = []
        for i, text in enumerate(GRUB_ENTRIES):
            lbl = Gtk.Label(label=f"  {text}  ")
            lbl.set_xalign(0)
            lbl.set_hexpand(False)
            ctx = lbl.get_style_context()
            ctx.add_class("grub-entry-selected" if i == 0 else "grub-entry")
            center.pack_start(lbl, False, False, 0)
            self._entry_labels.append(lbl)

        # Footer
        ftr = Gtk.Label(label=GRUB_FOOTER)
        ftr.get_style_context().add_class("grub-footer")
        ftr.set_xalign(0)
        center.pack_start(ftr, False, False, 4)

        # Countdown label
        self._cd_label = Gtk.Label()
        self._cd_label.get_style_context().add_class("grub-countdown")
        self._cd_label.set_xalign(0)
        self._update_countdown_label()
        center.pack_start(self._cd_label, False, False, 0)

        # Hint
        hint = Gtk.Label(
            label="   Press any key to stop automatic boot   "
        )
        hint.get_style_context().add_class("grub-hint")
        hint.set_xalign(0)
        center.pack_start(hint, False, False, 4)

        # Key handler
        self.set_can_focus(True)
        self.connect("key-press-event", self._on_key)

    # ── Helpers ───────────────────────────────────────────────────────────────

    def _update_countdown_label(self):
        self._cd_label.set_text(
            f"   The highlighted entry will be executed automatically in {self._countdown}s."
        )

    def _set_selected(self, idx):
        old = self._entry_labels[self._selected]
        old.get_style_context().remove_class("grub-entry-selected")
        old.get_style_context().add_class("grub-entry")

        self._selected = idx % len(GRUB_ENTRIES)
        new = self._entry_labels[self._selected]
        new.get_style_context().remove_class("grub-entry")
        new.get_style_context().add_class("grub-entry-selected")

    # ── Countdown ─────────────────────────────────────────────────────────────

    def _start_countdown(self):
        self._cd_source = GLib.timeout_add(1000, self._tick)

    def _stop_countdown(self):
        if hasattr(self, "_cd_source") and self._cd_source:
            GLib.source_remove(self._cd_source)
            self._cd_source = None

    def _tick(self):
        self._countdown -= 1
        if self._countdown <= 0:
            self._boot()
            return False
        self._update_countdown_label()
        return True

    def _boot(self):
        self._stop_countdown()
        self._on_boot(GRUB_ENTRIES[self._selected])

    # ── Key events ────────────────────────────────────────────────────────────

    def _on_key(self, _widget, event):
        key = event.keyval
        if key == Gdk.KEY_Up:
            self._stop_countdown()
            self._cd_label.set_text("   Automatic boot cancelled.")
            self._set_selected(self._selected - 1)
            return True
        if key == Gdk.KEY_Down:
            self._stop_countdown()
            self._cd_label.set_text("   Automatic boot cancelled.")
            self._set_selected(self._selected + 1)
            return True
        if key in (Gdk.KEY_Return, Gdk.KEY_KP_Enter):
            self._boot()
            return True
        # Any other key stops the countdown
        if key not in (Gdk.KEY_Shift_L, Gdk.KEY_Shift_R,
                       Gdk.KEY_Control_L, Gdk.KEY_Control_R,
                       Gdk.KEY_Alt_L, Gdk.KEY_Alt_R):
            self._stop_countdown()
            self._cd_label.set_text("   Automatic boot cancelled. Press Enter to boot.")
        return False
