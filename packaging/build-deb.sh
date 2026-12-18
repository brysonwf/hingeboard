#!/bin/sh
# SPDX-License-Identifier: GPL-2.0-or-later
# Builds Hingeboard as ONE package: the Rust keyboard/trackpad app, the laptop session, the dock watcher, the taskbar's
# status corner and the installer, with the desktop it needs as dependencies. Run on the target architecture (the
# phone: cargo builds natively there). Output: dist/hingeboard_<version>_<arch>.deb; install: sudo apt install ./that.deb
# The package's postinst runs session/install.sh for the phone's user (uid 1000, or HB_USER).
set -e
cd "$(dirname "$(readlink -f "$0")")/.."
V=$(tr -d '\r' < Cargo.toml | sed -n 's/^version = "\(.*\)"/\1/p' | head -1)
A=$(dpkg --print-architecture)
cargo build --release
D=$(mktemp -d)
trap 'rm -rf "$D"' EXIT
L=$D/usr/lib/hingeboard
mkdir -p "$L" "$D/DEBIAN" "$D/usr/share/doc/hingeboard"
install -m755 target/release/hingeboard "$L/"
for f in session/*; do tr -d '\r' < "$f" > "$L/$(basename "$f")"; chmod 755 "$L/$(basename "$f")"; done
cp LICENSE README.md "$D/usr/share/doc/hingeboard/"
cat > "$D/DEBIAN/control" <<CTL
Package: hingeboard
Version: $V
Architecture: $A
Maintainer: brysonwf <10244083+brysonwf@users.noreply.github.com>
Section: x11
Priority: optional
Depends: libgtk-4-1, libgtk4-layer-shell0, labwc, lxqt-panel, pcmanfm-qt, lxqt-notificationd, lxqt-powermanagement,
 wlr-randr, wayland-utils, qt6-svg-plugins, papirus-icon-theme, iw, python3-evdev
Recommends: modemmanager, foot, alsa-utils
Homepage: https://github.com/brysonwf/hingeboard
Description: laptop mode for two-screen Linux phones
 One screen becomes a keyboard (with dictation and a gamepad mode), the other a trackpad or the desktop; plug in a
 monitor and a full LXQt desktop opens on it, with the phone's panels as keyboard and trackpad.
CTL
cat > "$D/DEBIAN/postinst" <<'PI'
#!/bin/sh
set -e
[ "$1" = configure ] || exit 0
U=${HB_USER:-$(getent passwd 1000 | cut -d: -f1)}
HB_USER=${U:-user} sh /usr/lib/hingeboard/install.sh
command -v systemctl > /dev/null && systemctl daemon-reload || true
command -v udevadm > /dev/null && udevadm trigger --subsystem-match=misc --sysname-match=uinput || true
PI
cat > "$D/DEBIAN/prerm" <<'PR'
#!/bin/sh
[ "$1" = remove ] || exit 0
systemctl disable --now hingeboard-dock-watch.service 2> /dev/null || true
rm -f /usr/local/bin/hingeboard /usr/local/bin/hingeboard-session /usr/local/bin/hingeboard-dock-watch \
	/usr/local/bin/hingeboard-status /usr/local/bin/hingeboard-touchpad.py
PR
chmod 755 "$D/DEBIAN/postinst" "$D/DEBIAN/prerm"
mkdir -p dist
dpkg-deb --root-owner-group --build "$D" "dist/hingeboard_${V}_${A}.deb"
