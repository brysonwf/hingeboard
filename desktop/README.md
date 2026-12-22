# The desktop on the monitor

A stock MATE desktop with our own dock. Stock first: a setting before a program.

| Part | Where |
|---|---|
| Starts MATE full screen on the monitor | `session/hingeboard-mate`, `.service` |
| Look, keys, icon places (once per user) | `session/hingeboard-mate-setup` |
| Dock, Start, tray | `dock/` |
| Drives, SIM card and trash icons | `desktop/icons/Hingeboard` (to `/usr/share/icons`) |
| SIM card on the desktop, and its window | `desktop/hingeboard-sim` (to `/usr/local/bin`; needs ModemManager, libadwaita) |
| Screensaver: the stock Matrix without its pause | `desktop/hingeboard-matrix.desktop` (to `/usr/share/applications/screensavers`) |
| OpenDuo only: its interface makes room, and the desktop comes back with the compositor | `desktop/openduo/` |

Packages: mate-desktop-environment-core, mate-screensaver, xscreensaver-data, xscreensaver-gl, xwayland, python3-xlib,
python3-gi-cairo, gir1.2-wnck-3.0, gir1.2-adw-1, mint-y-icons, arc-theme.

## Learned
- Caja's desktop has no automatic sorting, and its grid grows with the icons, so `hingeboard-mate-setup` sets the places.
  A new drive lands one column further right; drag it once and Caja remembers it by name.
- The stock OpenGL screensavers pause 20 to 30 ms between pictures (25 to 35 a second at 4K). `--delay 0` gives 50 to 60.
- mate-screensaver closes on a key, or when the pointer moves a tenth of the screen.
- OpenDuo's `/usr/local/bin/duo-shell` is a link: install the patched one onto its target.
- GTK 3 sends one right-click to the dock twice until the handler returns True.
