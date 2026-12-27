# The desktop on the monitor

A stock MATE desktop with our own dock. Stock first: a setting before a program.

| Part | Where |
|---|---|
| Starts MATE full screen on the monitor | `session/hingeboard-mate`, `.service` |
| Look, keys, icon places (once per user) | `session/hingeboard-mate-setup` |
| Dock, Start, tray | `dock/` |
| Hard drive (Caja's home icon), drives, SIM card and trash icons | `desktop/icons/Hingeboard` (to `/usr/share/icons`) |
| SIM card on the desktop, and its window | `desktop/hingeboard-sim` (to `/usr/local/bin`; needs ModemManager, libadwaita) |
| Screensaver: the stock Matrix without its pause | `desktop/hingeboard-matrix.desktop` (to `/usr/share/applications/screensavers`) |
| 4K photos for the desktop and the stock slideshow screensaver | `desktop/photos.sh FOLDER` fetches them (list: `photos.tsv`, all CC0) to `/usr/share/backgrounds/hingeboard`; `hingeboard-photos.xml` to `/usr/share/mate-background-properties`; `hingeboard-photos.desktop` |
| Duo 2 only: programs see two cameras, front and back, so the Camera app has one flip button | `packaging/wireplumber/` |
| OpenDuo only: the compositor settings the desktop needs, and memory in 2 MB pieces, at installation | `packaging/hingeboard-openduo`, `packaging/tmpfiles/` |
| OpenDuo only: its interface makes room, and the desktop comes back with the compositor | `desktop/openduo/` |

Packages: mate-desktop-environment-core, mate-screensaver, xscreensaver-data, xscreensaver-gl, xwayland, python3-xlib,
python3-gi-cairo, gir1.2-wnck-3.0, gir1.2-adw-1, mint-y-icons, arc-theme, fonts-inter.

## Learned
- Caja's desktop has no automatic sorting, and its grid grows with the icons, so `hingeboard-mate-setup` sets the places.
  A new drive lands one column further right; drag it once and Caja remembers it by name.
- The stock OpenGL screensavers pause 20 to 30 ms between pictures (25 to 35 a second at 4K). `--delay 0` gives 50 to 60.
- mate-screensaver closes on a key, or when the pointer moves a tenth of the screen.
- OpenDuo's `/usr/local/bin/duo-shell` is a link: install the patched one onto its target.
- GTK 3 sends one right-click to the dock twice until the handler returns True.
- "I can't resize windows": the edges worked, but only 11 px could be grabbed and the arrow was 24 px on a 4K screen.
  `hingeboard-mate-setup` copies Arc-Dark's window theme with wider edges to `~/.themes/Hingeboard`; pointer size 48.
- A window without its own .desktop file name (a caja folder) is matched to the pinned program that runs the same command.
