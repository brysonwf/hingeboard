# What goes with the desktop on the monitor

The desktop itself is OpenDuo's, with its own taskbar and menus. Until 0.5.1 it was MATE with a dock of our own, and in 0.7 the taskbar
looked like a dock: see this repository's history.

| Part | Where |
|---|---|
| Hard drive, drives, SIM card and trash icons (an icon theme, nothing selects it by itself) | `desktop/icons/Hingeboard` (to `/usr/share/icons`) |
| A window with all about the SIM card | `desktop/hingeboard-sim` (needs ModemManager, libadwaita) |
| Our backgrounds, and the program that draws them | `desktop/backgrounds`, `desktop/wallpapers.mjs` (to `/usr/share/backgrounds/hingeboard`) |
| 4K photos | `desktop/photos.sh FOLDER` fetches them (list: `photos.tsv`, all CC0) |
| OpenDuo only: the compositor settings, and memory in 2 MB pieces, at installation | `packaging/hingeboard-openduo`, `packaging/tmpfiles/` |

`desktop/openduo/` holds the patches that made OpenDuo's interface step aside for MATE. OpenDuo's desktop needs it to stay.
