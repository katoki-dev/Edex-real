"""
VTE-based terminal widget with multiple tabs.

Uses libvte (the same backend as GNOME Terminal) for real PTY terminal
emulation including colours, readline, ncurses apps, etc.
"""

import gi
import os

gi.require_version("Gtk", "3.0")
gi.require_version("Vte", "2.91")
from gi.repository import Gtk, Vte, GLib, Gdk


# Default shell
_SHELL = os.environ.get("SHELL", "/bin/bash")

# eDEX colour palette (16-colour overrides inside VTE)
_PALETTE_FG = "#b0fff0"
_PALETTE_BG = "#030a0a"


def _rgba(hex_str: str) -> Gdk.RGBA:
    c = Gdk.RGBA()
    c.parse(hex_str)
    return c


# 16-colour ANSI palette tuned for eDEX style
_PALETTE = [
    _rgba("#1a1a1a"),  # 0  Black
    _rgba("#ff3366"),  # 1  Red
    _rgba("#00ff88"),  # 2  Green
    _rgba("#ffcc00"),  # 3  Yellow
    _rgba("#3399ff"),  # 4  Blue
    _rgba("#cc66ff"),  # 5  Magenta
    _rgba("#00ffe1"),  # 6  Cyan
    _rgba("#b0fff0"),  # 7  White
    _rgba("#555555"),  # 8  Bright Black
    _rgba("#ff6699"),  # 9  Bright Red
    _rgba("#66ffaa"),  # 10 Bright Green
    _rgba("#ffdd55"),  # 11 Bright Yellow
    _rgba("#66aaff"),  # 12 Bright Blue
    _rgba("#dd99ff"),  # 13 Bright Magenta
    _rgba("#66ffee"),  # 14 Bright Cyan
    _rgba("#ffffff"),  # 15 Bright White
]


class TerminalTab(Gtk.Box):
    """Single VTE terminal pane."""

    def __init__(self, tab_number: int, on_title_change=None):
        super().__init__(orientation=Gtk.Orientation.VERTICAL)
        self.tab_number = tab_number
        self._on_title_change = on_title_change
        self._build_terminal()

    def _build_terminal(self):
        self._vte = Vte.Terminal()
        self._vte.set_hexpand(True)
        self._vte.set_vexpand(True)

        # Colours
        fg = _rgba(_PALETTE_FG)
        bg = _rgba(_PALETTE_BG)
        self._vte.set_colors(fg, bg, _PALETTE)

        # Font
        from gi.repository import Pango
        font = Pango.FontDescription("Ubuntu Mono 11")
        self._vte.set_font(font)

        # Scrollback
        self._vte.set_scrollback_lines(5000)

        # Cursor style: block, blinking
        self._vte.set_cursor_shape(Vte.CursorShape.BLOCK)
        self._vte.set_cursor_blink_mode(Vte.CursorBlinkMode.ON)

        # Mouse pointer
        self._vte.set_mouse_autohide(True)

        # Title change
        self._vte.connect("window-title-changed", self._on_vte_title)

        # Scrollbar
        scroll = Gtk.Scrollbar(
            orientation=Gtk.Orientation.VERTICAL,
            adjustment=self._vte.get_vadjustment(),
        )

        row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL)
        row.pack_start(self._vte, True, True, 0)
        row.pack_start(scroll, False, False, 0)
        self.pack_start(row, True, True, 0)

        self._spawn()

    def _spawn(self):
        self._vte.spawn_async(
            Vte.PtyFlags.DEFAULT,
            os.path.expanduser("~"),
            [_SHELL],
            None,           # env (inherit)
            GLib.SpawnFlags.DEFAULT,
            None, None,
            -1,
            None,
            self._on_spawn_done,
        )

    def _on_spawn_done(self, terminal, pid, error):
        if error:
            self._vte.feed(
                f"\r\n[spawn error: {error}]\r\n".encode()
            )

    def _on_vte_title(self, terminal):
        title = terminal.get_window_title() or f"TERM {self.tab_number}"
        if self._on_title_change:
            self._on_title_change(self.tab_number, title)

    @property
    def vte(self) -> Vte.Terminal:
        return self._vte


class TerminalWidget(Gtk.Box):
    """Notebook of TerminalTab widgets with a + button to add new tabs."""

    def __init__(self):
        super().__init__(orientation=Gtk.Orientation.VERTICAL)
        self.get_style_context().add_class("terminal-outer")
        self._tab_count = 0
        self._tabs: dict[int, tuple[TerminalTab, Gtk.Label]] = {}

        self._notebook = Gtk.Notebook()
        self._notebook.set_hexpand(True)
        self._notebook.set_vexpand(True)
        self._notebook.set_scrollable(True)

        # New-tab button in the action area
        new_btn = Gtk.Button(label="+")
        new_btn.get_style_context().add_class("new-tab-button")
        new_btn.set_relief(Gtk.ReliefStyle.NONE)
        new_btn.connect("clicked", lambda _: self.add_tab())
        new_btn.show()
        self._notebook.set_action_widget(new_btn, Gtk.PackType.END)

        self.pack_start(self._notebook, True, True, 0)

        # Start with 2 tabs
        self.add_tab()
        self.add_tab()

        # Keyboard shortcuts
        self._notebook.connect("key-press-event", self._on_key)

    def add_tab(self):
        self._tab_count += 1
        n = self._tab_count

        tab = TerminalTab(n, on_title_change=self._update_tab_label)

        # Tab label
        label_box = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=4)
        lbl = Gtk.Label(label=f"TERM {n}")
        lbl.set_max_width_chars(14)
        lbl.set_ellipsize(3)
        label_box.pack_start(lbl, True, True, 0)

        # Close button
        close_btn = Gtk.Button(label="✕")
        close_btn.set_relief(Gtk.ReliefStyle.NONE)
        close_btn.get_style_context().add_class("panel-indicator")
        close_btn.connect("clicked", lambda _b, _n=n: self._close_tab(_n))
        label_box.pack_start(close_btn, False, False, 0)
        label_box.show_all()

        tab.show_all()
        page = self._notebook.append_page(tab, label_box)
        self._notebook.set_current_page(page)
        self._tabs[n] = (tab, lbl)

        # Focus terminal
        GLib.idle_add(tab.vte.grab_focus)

    def _close_tab(self, n: int):
        if len(self._tabs) <= 1:
            return  # keep at least one tab
        tab, _ = self._tabs.pop(n)
        page = self._notebook.page_num(tab)
        if page >= 0:
            self._notebook.remove_page(page)

    def _update_tab_label(self, n: int, title: str):
        if n in self._tabs:
            _, lbl = self._tabs[n]
            short = (title[:12] + "…") if len(title) > 13 else title
            lbl.set_text(short)

    def _on_key(self, _widget, event):
        state = event.state
        ctrl = bool(state & Gdk.ModifierType.CONTROL_MASK)
        shift = bool(state & Gdk.ModifierType.SHIFT_MASK)
        key = event.keyval

        if ctrl and key == Gdk.KEY_Tab:
            cur = self._notebook.get_current_page()
            nxt = (cur + 1) % self._notebook.get_n_pages()
            self._notebook.set_current_page(nxt)
            return True
        if ctrl and shift and key == Gdk.KEY_N:
            self.add_tab()
            return True
        return False
