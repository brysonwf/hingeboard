# What goes with the desktop on the monitor

The desktop itself is OpenDuo's, and so is its taskbar; `taskbar/` gives that the look of a dock. Until 0.5.1 the desktop was MATE with a dock of our
own: see this repository's history.

| Part | Where |
|---|---|
| Hard drive, drives, SIM card and trash icons (an icon theme, nothing selects it by itself) | `desktop/icons/Hingeboard` (to `/usr/share/icons`) |
| A window with all about the SIM card | `desktop/hingeboard-sim` (needs ModemManager, libadwaita) |
| The taskbar's look: size and hiding in `~/.config/hingeboard/dock.json` (`size`, `hide`); the plain taskbar: an empty file `~/.config/duo-shell/plain-taskbar` | `taskbar/hbtaskbar`, loaded by `packaging/hingeboard-taskbar` |
| The launcher's icon, a Surface Duo with Hingeboard on it: how it is rendered (Blender) | `desktop/launcher` |
| Our backgrounds, and the program that draws them | `desktop/backgrounds`, `desktop/wallpapers.mjs` (to `/usr/share/backgrounds/hingeboard`) |
| 4K photos | `desktop/photos.sh FOLDER` fetches them (list: `photos.tsv`, all CC0) |
| OpenDuo only: the compositor settings, and memory in 2 MB pieces, at installation | `packaging/hingeboard-openduo`, `packaging/tmpfiles/` |

`desktop/openduo/` holds the patches that made OpenDuo's interface step aside for MATE. OpenDuo's desktop needs it to stay.
