"""
System monitor side panel.

Shows CPU, RAM, disk, and network stats using psutil, updated every 1.5 s.
Draws simple bar charts via Cairo on a DrawingArea.
"""

import gi
import psutil
import time
import math

gi.require_version("Gtk", "3.0")
from gi.repository import Gtk, GLib, Gdk
try:
    import cairo
    _HAS_CAIRO = True
except ImportError:
    _HAS_CAIRO = False


_HISTORY = 60   # number of data points to keep
_FG  = (0.00, 1.00, 0.88)   # --c-primary  #00ffe1
_FG2 = (0.00, 1.00, 0.53)   # --c-accent   #00ff88
_DIM = (0.10, 0.29, 0.27)   # --c-dim      #1a4a44
_WARN = (1.0, 0.60, 0.0)    # #ff9900
_DANGER = (1.0, 0.20, 0.40) # #ff3366


def _bytes_human(n: float) -> str:
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if abs(n) < 1024:
            return f"{n:.1f} {unit}"
        n /= 1024
    return f"{n:.1f} PB"


def _secs_human(s: float) -> str:
    d, s = divmod(int(s), 86400)
    h, s = divmod(s, 3600)
    m, s = divmod(s, 60)
    parts = []
    if d:
        parts.append(f"{d}d")
    if h:
        parts.append(f"{h}h")
    if m:
        parts.append(f"{m}m")
    parts.append(f"{s}s")
    return " ".join(parts)


class _MiniChart(Gtk.DrawingArea):
    """Cairo sparkline chart."""

    def __init__(self, history_ref: list, height: int = 48,
                 dual: tuple | None = None, dual_ref: list | None = None):
        super().__init__()
        self._hist = history_ref
        self._dual = dual          # colour for second line
        self._dual_ref = dual_ref
        self.set_size_request(-1, height)
        self.set_hexpand(True)
        self.connect("draw", self._draw)

    def _draw(self, _widget, cr):
        w = self.get_allocated_width()
        h = self.get_allocated_height()

        # Background
        cr.set_source_rgb(*_DIM)
        cr.rectangle(0, 0, w, h)
        cr.fill()

        def _draw_line(hist, colour):
            if len(hist) < 2:
                return
            cr.set_source_rgb(*colour)
            cr.set_line_width(1.2)
            step = w / max(len(hist) - 1, 1)
            pts = list(hist)
            cr.move_to(0, h - (pts[0] / 100.0) * h)
            for i, v in enumerate(pts[1:], 1):
                cr.line_to(i * step, h - (v / 100.0) * h)
            cr.stroke()

        _draw_line(self._hist, _FG)
        if self._dual and self._dual_ref:
            _draw_line(self._dual_ref, _FG2)

        return False


class _Section(Gtk.Box):
    def __init__(self, title: str):
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        self.set_margin_bottom(10)
        lbl = Gtk.Label(label=title)
        lbl.get_style_context().add_class("panel-section-title")
        lbl.set_xalign(0)
        self.pack_start(lbl, False, False, 0)


class SysMonLeft(Gtk.Box):
    """Left sidebar: OS info + CPU + RAM + network."""

    def __init__(self):
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        self.get_style_context().add_class("side-panel")
        self.set_vexpand(True)

        self._cpu_history:  list[float] = [0.0] * _HISTORY
        self._ram_history:  list[float] = [0.0] * _HISTORY
        self._net_in_hist:  list[float] = [0.0] * _HISTORY
        self._net_out_hist: list[float] = [0.0] * _HISTORY
        self._prev_net_io = psutil.net_io_counters()
        self._prev_net_time = time.monotonic()

        scroll = Gtk.ScrolledWindow()
        scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        scroll.set_vexpand(True)
        inner = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        scroll.add(inner)
        self.pack_start(scroll, True, True, 0)

        self._build_os_section(inner)
        self._build_cpu_section(inner)
        self._build_ram_section(inner)
        self._build_net_section(inner)

        GLib.timeout_add(1500, self._update)

    # ── OS section ────────────────────────────────────────────────────────────

    def _build_os_section(self, parent):
        sec = _Section("SYSTEM")
        parent.pack_start(sec, False, False, 0)

        import platform, socket
        grid = Gtk.Grid()
        grid.set_column_spacing(8)
        grid.set_row_spacing(2)
        sec.pack_start(grid, False, False, 0)

        try:
            distro = platform.freedesktop_os_release().get("PRETTY_NAME",
                      platform.system())
        except Exception:
            distro = platform.system()

        rows = [
            ("OS",       distro[:22]),
            ("Kernel",   platform.release()[:22]),
            ("Host",     socket.gethostname()),
            ("Arch",     platform.machine()),
        ]
        for r, (k, v) in enumerate(rows):
            kl = Gtk.Label(label=k)
            kl.get_style_context().add_class("kv-key")
            kl.set_xalign(0)
            vl = Gtk.Label(label=v)
            vl.get_style_context().add_class("kv-value")
            vl.set_xalign(0)
            grid.attach(kl, 0, r, 1, 1)
            grid.attach(vl, 1, r, 1, 1)

        self._uptime_label = Gtk.Label()
        self._uptime_label.get_style_context().add_class("kv-value")
        self._uptime_label.set_xalign(0)
        up_key = Gtk.Label(label="Uptime")
        up_key.get_style_context().add_class("kv-key")
        up_key.set_xalign(0)
        grid.attach(up_key, 0, len(rows), 1, 1)
        grid.attach(self._uptime_label, 1, len(rows), 1, 1)

    # ── CPU section ───────────────────────────────────────────────────────────

    def _build_cpu_section(self, parent):
        sec = _Section("CPU")
        parent.pack_start(sec, False, False, 0)

        # Load label
        hdr = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL)
        self._cpu_pct_lbl = Gtk.Label(label="0%")
        self._cpu_pct_lbl.get_style_context().add_class("metric-pct")
        self._cpu_temp_lbl = Gtk.Label(label="")
        self._cpu_temp_lbl.get_style_context().add_class("kv-key")
        hdr.pack_start(self._cpu_pct_lbl, False, False, 0)
        hdr.pack_end(self._cpu_temp_lbl, False, False, 0)
        sec.pack_start(hdr, False, False, 0)

        # Chart
        self._cpu_chart = _MiniChart(self._cpu_history)
        sec.pack_start(self._cpu_chart, False, False, 2)

        # Progress bar
        self._cpu_bar = Gtk.ProgressBar()
        self._cpu_bar.set_fraction(0)
        sec.pack_start(self._cpu_bar, False, False, 0)

        # Per-core bars (up to 8)
        n_cores = min(psutil.cpu_count(logical=True) or 1, 8)
        self._core_bars: list[Gtk.ProgressBar] = []
        grid = Gtk.Grid()
        grid.set_column_spacing(2)
        grid.set_row_spacing(2)
        for i in range(n_cores):
            col = i % 4
            row = i // 4
            vbox = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
            lbl = Gtk.Label(label=f"C{i}")
            lbl.get_style_context().add_class("kv-key")
            bar = Gtk.ProgressBar()
            bar.set_orientation(Gtk.Orientation.VERTICAL)
            bar.set_inverted(True)
            bar.set_fraction(0)
            bar.set_size_request(14, 30)
            vbox.pack_start(bar, False, False, 0)
            vbox.pack_start(lbl, False, False, 0)
            grid.attach(vbox, col, row, 1, 1)
            self._core_bars.append(bar)
        sec.pack_start(grid, False, False, 2)

    # ── RAM section ───────────────────────────────────────────────────────────

    def _build_ram_section(self, parent):
        sec = _Section("MEMORY")
        parent.pack_start(sec, False, False, 0)

        hdr = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL)
        self._ram_pct_lbl = Gtk.Label(label="0%")
        self._ram_pct_lbl.get_style_context().add_class("metric-pct")
        self._ram_used_lbl = Gtk.Label(label="")
        self._ram_used_lbl.get_style_context().add_class("kv-key")
        hdr.pack_start(self._ram_pct_lbl, False, False, 0)
        hdr.pack_end(self._ram_used_lbl, False, False, 0)
        sec.pack_start(hdr, False, False, 0)

        self._ram_chart = _MiniChart(self._ram_history)
        sec.pack_start(self._ram_chart, False, False, 2)

        self._ram_bar = Gtk.ProgressBar()
        self._ram_bar.set_fraction(0)
        sec.pack_start(self._ram_bar, False, False, 0)

        self._swap_lbl = Gtk.Label(label="Swap: -")
        self._swap_lbl.get_style_context().add_class("kv-key")
        self._swap_lbl.set_xalign(0)
        sec.pack_start(self._swap_lbl, False, False, 2)

    # ── Network section ───────────────────────────────────────────────────────

    def _build_net_section(self, parent):
        sec = _Section("NETWORK")
        parent.pack_start(sec, False, False, 0)

        self._net_chart = _MiniChart(
            self._net_in_hist, dual=_FG2, dual_ref=self._net_out_hist
        )
        sec.pack_start(self._net_chart, False, False, 2)

        grid = Gtk.Grid()
        grid.set_column_spacing(8)
        grid.set_row_spacing(2)
        sec.pack_start(grid, False, False, 0)

        self._net_in_lbl  = Gtk.Label(label="↓ -")
        self._net_out_lbl = Gtk.Label(label="↑ -")
        for lbl in (self._net_in_lbl, self._net_out_lbl):
            lbl.get_style_context().add_class("kv-value")
            lbl.set_xalign(0)

        ki = Gtk.Label(label="In"); ki.get_style_context().add_class("kv-key"); ki.set_xalign(0)
        ko = Gtk.Label(label="Out"); ko.get_style_context().add_class("kv-key"); ko.set_xalign(0)
        grid.attach(ki, 0, 0, 1, 1)
        grid.attach(self._net_in_lbl, 1, 0, 1, 1)
        grid.attach(ko, 0, 1, 1, 1)
        grid.attach(self._net_out_lbl, 1, 1, 1, 1)

    # ── Update ────────────────────────────────────────────────────────────────

    def _update(self):
        try:
            # Uptime
            boot = psutil.boot_time()
            self._uptime_label.set_text(_secs_human(time.time() - boot))

            # CPU
            overall = psutil.cpu_percent(interval=None)
            per_cpu = psutil.cpu_percent(percpu=True, interval=None)
            self._cpu_history.append(overall)
            if len(self._cpu_history) > _HISTORY:
                self._cpu_history.pop(0)
            self._cpu_pct_lbl.set_text(f"{overall:.1f}%")
            self._cpu_bar.set_fraction(overall / 100.0)
            colour = "danger" if overall > 85 else ("warn" if overall > 60 else "")
            ctx = self._cpu_bar.get_style_context()
            for c in ("warn", "danger"):
                ctx.remove_class(c)
            if colour:
                ctx.add_class(colour)
            for i, bar in enumerate(self._core_bars):
                if i < len(per_cpu):
                    bar.set_fraction(per_cpu[i] / 100.0)
            # Temperature
            try:
                temps = psutil.sensors_temperatures()
                if temps:
                    all_t = [t.current for ts in temps.values() for t in ts]
                    if all_t:
                        self._cpu_temp_lbl.set_text(f"{max(all_t):.0f}°C")
            except Exception:
                pass
            self._cpu_chart.queue_draw()

            # RAM
            vm = psutil.virtual_memory()
            pct = vm.percent
            self._ram_history.append(pct)
            if len(self._ram_history) > _HISTORY:
                self._ram_history.pop(0)
            self._ram_pct_lbl.set_text(f"{pct:.1f}%")
            self._ram_used_lbl.set_text(
                f"{_bytes_human(vm.used)} / {_bytes_human(vm.total)}"
            )
            self._ram_bar.set_fraction(pct / 100.0)
            ctx = self._ram_bar.get_style_context()
            for c in ("warn", "danger"):
                ctx.remove_class(c)
            if pct > 85:
                ctx.add_class("danger")
            elif pct > 65:
                ctx.add_class("warn")
            swap = psutil.swap_memory()
            self._swap_lbl.set_text(
                f"Swap: {_bytes_human(swap.used)} / {_bytes_human(swap.total)}"
            )
            self._ram_chart.queue_draw()

            # Network
            now_io = psutil.net_io_counters()
            now_t = time.monotonic()
            dt = max(now_t - self._prev_net_time, 0.001)
            rx = (now_io.bytes_recv - self._prev_net_io.bytes_recv) / dt
            tx = (now_io.bytes_sent - self._prev_net_io.bytes_sent) / dt
            self._prev_net_io = now_io
            self._prev_net_time = now_t

            # Normalise to 0-100 for chart (cap at 10 MB/s = 100%)
            self._net_in_hist.append(min(rx / 104857.6, 100))
            self._net_out_hist.append(min(tx / 104857.6, 100))
            if len(self._net_in_hist) > _HISTORY:
                self._net_in_hist.pop(0)
            if len(self._net_out_hist) > _HISTORY:
                self._net_out_hist.pop(0)
            self._net_in_lbl.set_text(f"↓ {_bytes_human(rx)}/s")
            self._net_out_lbl.set_text(f"↑ {_bytes_human(tx)}/s")
            self._net_chart.queue_draw()

        except Exception:
            pass
        return True


class SysMonRight(Gtk.Box):
    """Right sidebar: disk usage."""

    def __init__(self):
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        self.get_style_context().add_class("side-panel-right")
        self.set_vexpand(True)

        scroll = Gtk.ScrolledWindow()
        scroll.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.AUTOMATIC)
        scroll.set_vexpand(True)
        inner = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        scroll.add(inner)
        self.pack_start(scroll, True, True, 0)

        self._disk_box = inner
        self._build_disk_section(inner)

        GLib.timeout_add(5000, self._update_disk)

    def _build_disk_section(self, parent):
        sec = _Section("DISK")
        parent.pack_start(sec, False, False, 0)
        self._disk_entries_box = Gtk.Box(
            orientation=Gtk.Orientation.VERTICAL, spacing=4
        )
        sec.pack_start(self._disk_entries_box, False, False, 0)
        self._refresh_disk_entries()

    def _refresh_disk_entries(self):
        for child in self._disk_entries_box.get_children():
            self._disk_entries_box.remove(child)

        try:
            partitions = psutil.disk_partitions(all=False)
        except Exception:
            return

        for part in partitions[:6]:
            try:
                usage = psutil.disk_usage(part.mountpoint)
            except Exception:
                continue

            pct = usage.percent
            vbox = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)

            # Label row
            lbl_row = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL)
            mount_lbl = Gtk.Label(label=part.mountpoint[:18])
            mount_lbl.get_style_context().add_class("kv-key")
            mount_lbl.set_xalign(0)
            pct_lbl = Gtk.Label(label=f"{pct:.0f}%")
            pct_lbl.get_style_context().add_class("metric-pct")
            pct_lbl.set_xalign(1)
            lbl_row.pack_start(mount_lbl, True, True, 0)
            lbl_row.pack_start(pct_lbl, False, False, 0)
            vbox.pack_start(lbl_row, False, False, 0)

            # Sub-label
            size_lbl = Gtk.Label(
                label=f"{_bytes_human(usage.used)} / {_bytes_human(usage.total)}"
            )
            size_lbl.get_style_context().add_class("kv-key")
            size_lbl.set_xalign(0)
            vbox.pack_start(size_lbl, False, False, 0)

            # Bar
            bar = Gtk.ProgressBar()
            bar.set_fraction(pct / 100.0)
            ctx = bar.get_style_context()
            if pct > 90:
                ctx.add_class("danger")
            elif pct > 75:
                ctx.add_class("warn")
            vbox.pack_start(bar, False, False, 0)

            self._disk_entries_box.pack_start(vbox, False, False, 4)

        self._disk_entries_box.show_all()

    def _update_disk(self):
        self._refresh_disk_entries()
        return True
