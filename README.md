# eDEX-REAL

A realistic, native GTK3 desktop application for Ubuntu/Linux that combines the
sci-fi eDEX-UI aesthetic with a full Ubuntu boot sequence and a functional
GNOME-style desktop.

## Features

### Boot Sequence (Ubuntu-authentic)
1. **GRUB screen** — text-mode bootloader menu with countdown timer and
   keyboard navigation (↑ ↓ Enter)
2. **Boot splash** — Ubuntu purple Plymouth-style splash with animated dots
   and real kernel-message labels
3. **GDM login screen** — clock, user avatar, hostname, password field with
   shake-on-error animation

### Desktop (after login)
- **Top GNOME panel** — Activities button, app menu, live clock, indicators
- **Multiple VTE terminals** — real PTY shells (same backend as GNOME
  Terminal) in a tabbed notebook; add/close tabs freely
- **System monitor sidebar (left)** — live CPU load + per-core bars + sparkline
  chart, RAM usage, network in/out with sparkline, uptime, OS info
- **File manager panel (right)** — navigable directory browser with file-type
  icons, up/home navigation, and file stat info
- **Disk usage sidebar (right)** — per-partition bars with colour coding
- **Status bar** — keyboard shortcuts reference

## Requirements

| Dependency | Source |
|---|---|
| Python 3.10+ | system |
| PyGObject (gi) | `python3-gi`, `python3-gi-cairo` |
| GTK 3 | `libgtk-3-0` |
| VTE 2.91 | `gir1.2-vte-2.91` |
| psutil | `python3-psutil` or `pip install psutil` |

### Ubuntu / Debian install

```bash
sudo apt install python3-gi python3-gi-cairo gir1.2-gtk-3.0 \
                 gir1.2-vte-2.91 python3-psutil
```

## Running

```bash
git clone https://github.com/katoki-dev/Edex-real.git
cd Edex-real
pip install -r requirements.txt      # or use apt above
python3 edex_real.py
```

## Keyboard shortcuts (inside the desktop)

| Shortcut | Action |
|---|---|
| `Ctrl+Tab` | Switch to next terminal tab |
| `Ctrl+Shift+N` | Open new terminal tab |
| `Ctrl+Shift+C` | Copy selection in terminal |
| `Ctrl+Shift+V` | Paste into terminal |
