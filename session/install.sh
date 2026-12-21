#!/bin/sh
# SPDX-License-Identifier: GPL-2.0-or-later
# Install Hingeboard into a root filesystem: the running system (default) or a mounted one (ROOT=/mnt/root). Run as
# root; idempotent. The desktop is KDE Plasma (2026-12-21, Bryson: "Replace lxqt"): with a monitor, hingeboard-plasma
# turns the phone's panels into the keyboard and trackpad inside the Plasma session; the dock watcher starts and stops
# it. The labwc + LXQt laptop session of 0.1/0.2 is removed here (its files from older installs too).
# usage: [ROOT=/] [HB_USER=user] sh install.sh [--no-desktop]
#   --no-desktop  only the keyboard, touchpad and dictation (no dock watcher)
set -e
R=${ROOT:-}; U=${HB_USER:-user}; S=$(dirname "$(readlink -f "$0")")
DESKTOP=1; [ "$1" = --no-desktop ] && DESKTOP=0
# writes a new file then renames it into place: a running program or script (the keyboard, the dock watcher) keeps
# its old copy instead of "Text file busy" or reading a half-written script
put() { mkdir -p "$(dirname "$R$1")"; cat > "$R$1.hbnew"; chmod "${2:-644}" "$R$1.hbnew"; mv -f "$R$1.hbnew" "$R$1"; }

# the keyboard itself is the Rust build: from the package (packaging/build-deb.sh puts it next to this script) or
# installed by hand (cargo build --release; install -m755 target/release/hingeboard /usr/local/bin)
if [ -x "$S/hingeboard" ]; then put /usr/local/bin/hingeboard 755 < "$S/hingeboard"; fi
for f in hingeboard-touchpad.py hingeboard-plasma hingeboard-warp; do
	tr -d '\r' < "$S/$f" | put /usr/local/bin/$f 755
done
# the keyboard and touchpad create virtual input devices: /dev/uinput for the input group (the session user is in it)
echo 'KERNEL=="uinput", SUBSYSTEM=="misc", GROUP="input", MODE="0660", OPTIONS+="static_node=uinput"' |
	put /etc/udev/rules.d/70-hingeboard-uinput.rules

# the labwc + LXQt laptop session from older versions: gone (the user's own ~/.config files stay)
if [ -z "$R" ] && systemctl is-enabled --quiet hingeboard-desktop.service 2> /dev/null; then
	systemctl disable --now hingeboard-desktop.service || true
fi
rm -f "$R/etc/systemd/system/hingeboard-desktop.service" "$R/etc/sudoers.d/hingeboard-session" \
	"$R/etc/doas.d/hingeboard-session.conf" "$R/usr/share/wayland-sessions/hingeboard-desktop.desktop" \
	"$R/usr/local/bin/hingeboard-session" "$R/usr/local/bin/hingeboard-status"
rm -rf "$R/usr/local/share/hingeboard/labwc"
[ -f "$R/etc/doas.conf" ] && sed -i '/hingeboard-session args/d' "$R/etc/doas.conf"
echo "installed: keyboard, touchpad, dictation"
[ $DESKTOP = 1 ] || exit 0

# the app launcher (one, with the app's id): the keyboard itself; on OpenDuo it turns the other panel into duo-wc's
# laptop desk (duoctl set_laptop), with a monitor the panel into the trackpad. Older installs' launcher goes.
rm -f "$R/usr/local/share/applications/hingeboard.desktop"
put /usr/local/share/applications/io.github.brysonwf.Hingeboard.desktop <<EOF
[Desktop Entry]
Type=Application
Name=Hingeboard
Comment=Laptop mode: a keyboard with a trackpad (or a gamepad) on one screen
Exec=/usr/local/bin/hingeboard
Icon=input-keyboard
Categories=Utility;Accessibility;
Keywords=keyboard;laptop;trackpad;gamepad;
EOF
# a monitor plugged in -> keyboard + trackpad on the panels; unplugged -> the phone
tr -d '\r' < "$S/hingeboard-dock-watch" | put /usr/local/bin/hingeboard-dock-watch 755
put /etc/systemd/system/hingeboard-dock-watch.service <<EOF
[Unit]
Description=Hingeboard dock watcher (monitor plugged in -> keyboard + trackpad on the panels; unplugged -> phone)

[Service]
Environment=HB_USER=$U
ExecStart=/usr/local/bin/hingeboard-dock-watch
Restart=always
RestartSec=5

[Install]
WantedBy=multi-user.target
EOF
[ -z "$R" ] && systemctl daemon-reload 2> /dev/null || true
echo "installed: dock watcher for $U (Plasma)"
