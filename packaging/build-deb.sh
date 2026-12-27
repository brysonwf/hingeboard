#!/bin/sh
# SPDX-License-Identifier: GPL-2.0-or-later
# Builds Hingeboard as ONE package: the keyboard and trackpad (Rust), the Camera app, backgrounds and icons, and the services that
# bring them up when a monitor is plugged in. The desktop on the monitor is OpenDuo's. Everything it needs is a dependency.
#   sh packaging/build-deb.sh        on the phone (or any arm64 Debian); needs cargo, libgtk-4-dev, libgtk4-layer-shell-dev
#   HB_BIN=FILE HB_ARCH=arm64 sh packaging/build-deb.sh    with a hingeboard built elsewhere
# Output: dist/hingeboard_<version>_<arch>.deb. Install: sudo apt install ./that.deb
set -eu
cd "$(dirname "$(readlink -f "$0")")/.."
V=$(sed -n 's/^version = "\(.*\)"/\1/p' Cargo.toml | head -1)
A=${HB_ARCH:-$(dpkg --print-architecture)}
if [ -z "${HB_BIN:-}" ]; then
	cargo build --release
	HB_BIN=${CARGO_TARGET_DIR:-target}/release/hingeboard
fi
D=$(mktemp -d)
trap 'rm -rf "$D"' EXIT
chmod 755 "$D"
put() { mode=$1 to=$D/$2; shift 2; install -d "$to"; install -m "$mode" "$@" "$to/"; }

put 755 usr/bin "$HB_BIN" session/hingeboard-panels session/hingeboard-monitor session/hingeboard-ring session/hingeboard-warp \
	session/hingeboard-dark session/hingeboard-camera session/hingeboard-notice desktop/hingeboard-sim camera/hingeboard-photo
put 755 usr/sbin packaging/hingeboard-usb packaging/hingeboard-openduo packaging/hingeboard-taskbar
put 644 usr/lib/tmpfiles.d packaging/tmpfiles/hingeboard.conf
put 644 usr/share/wireplumber/wireplumber.conf.d device/surface-duo2/60-hingeboard-cameras.conf
put 644 usr/share/hingeboard device/surface-duo2/device.ini
put 644 usr/lib/hingeboard session/hingeboard-user
put 755 usr/lib/hingeboard/bin session/bin/snapshot
put 644 usr/lib/hingeboard/camera/hbphoto camera/hbphoto/*.py
put 644 usr/lib/hingeboard/taskbar/hbtaskbar taskbar/hbtaskbar/*.py taskbar/hbtaskbar/*.css taskbar/hbtaskbar/*.png
put 644 usr/share/backgrounds/hingeboard desktop/backgrounds/*.jpg
put 644 usr/lib/systemd/system packaging/systemd/*.service packaging/systemd/*.path
put 644 usr/lib/udev/rules.d packaging/udev/*.rules
put 644 usr/share/icons/Hingeboard desktop/icons/Hingeboard/index.theme
put 644 usr/share/icons/Hingeboard/scalable desktop/icons/Hingeboard/scalable/*.svg
put 644 usr/share/doc/hingeboard README.md
install -d "$D/etc/hingeboard"
: > "$D/etc/hingeboard/openduo-desktop" # OpenDuo's shell looks for it: it keeps the monitor's desktop while the panels are ours
install -m 644 LICENSE "$D/usr/share/doc/hingeboard/copyright"

mkdir "$D/DEBIAN"
cat > "$D/DEBIAN/control" <<CTL
Package: hingeboard
Version: $V
Architecture: $A
Maintainer: brysonwf <10244083+brysonwf@users.noreply.github.com>
Section: x11
Priority: optional
Depends: libgtk-4-1, libgtk4-layer-shell0, libglib2.0-bin, gsettings-desktop-schemas, python3, python3-evdev, python3-gi,
 python3-gi-cairo, gir1.2-gtk-4.0, gir1.2-gtk4layershell-1.0, gir1.2-adw-1, gir1.2-gstreamer-1.0, pipewire-bin, gstreamer1.0-gtk4, gstreamer1.0-pipewire,
 gstreamer1.0-libcamera, gstreamer1.0-plugins-good, gstreamer1.0-plugins-bad,
 librsvg2-common, fonts-inter
Recommends: umtp-responder, modemmanager
Homepage: https://github.com/brysonwf/hingeboard
Description: keyboard and trackpad for two-screen Linux phones on a monitor
 Plug a monitor into the phone and OpenDuo's desktop opens on it; the phone's two
 panels become its keyboard and a multitouch trackpad, its taskbar a dock. Plugged into a
 computer, the phone can be that computer's keyboard, trackpad and drive.
 Made for OpenDuo on the Surface Duo 2.
CTL
cat > "$D/DEBIAN/preinst" <<'PRE'
#!/bin/sh
set -e
# 0.2 wrote its files by script, where they would hide this package's: aside, not deleted
if [ "$1" = upgrade ] || [ "$1" = install ]; then
	B=/var/backups/hingeboard-0.2
	for f in /usr/local/bin/hingeboard /usr/local/bin/hingeboard-* /usr/local/sbin/usb-hid /etc/systemd/system/hingeboard-*.service \
		/etc/systemd/system/hingeboard-*.service.d /etc/udev/rules.d/7[01]-hingeboard-*.rules; do
		[ -e "$f" ] || continue
		dpkg -S "$f" > /dev/null 2>&1 && continue
		mkdir -p "$B$(dirname "$f")"
		rm -rf "${B:?}$f"
		mv "$f" "$B$f"
	done
fi
PRE
cat > "$D/DEBIAN/postinst" <<'PI'
#!/bin/sh
set -e
[ "$1" = configure ] || exit 0
. /usr/lib/hingeboard/hingeboard-user
[ -z "$HB_USER" ] || usermod -aG input "$HB_USER" # /dev/uinput: the keyboard and the trackpad are input devices
find /etc/systemd/system -name "hingeboard-*" -xtype l -delete # links to units that 0.2 had there
hingeboard-openduo
hingeboard-taskbar
if [ -d /run/systemd/system ]; then
	systemd-tmpfiles --create hingeboard.conf || true
	systemctl daemon-reload
	udevadm control --reload
	udevadm trigger --subsystem-match=misc --sysname-match=uinput || true
fi
systemctl enable --quiet hingeboard-monitor.service # a monitor plugged in brings the desktop up
systemctl enable --quiet hingeboard-taskbar.service hingeboard-taskbar.path # the dock's lines in OpenDuo's taskbar
[ ! -d /run/systemd/system ] || systemctl restart hingeboard-taskbar.path || true
PI
cat > "$D/DEBIAN/prerm" <<'PR'
#!/bin/sh
[ "$1" = remove ] || exit 0
systemctl disable --now --quiet hingeboard-monitor.service hingeboard-desk.service hingeboard-trackpad.service \
	hingeboard-taskbar.path hingeboard-taskbar.service 2> /dev/null || true
hingeboard-taskbar --remove || true
PR
cat > "$D/DEBIAN/postrm" <<'PO'
#!/bin/sh
[ ! -d /run/systemd/system ] || systemctl daemon-reload
PO
chmod 755 "$D"/DEBIAN/p*
mkdir -p dist
dpkg-deb --root-owner-group --build "$D" "dist/hingeboard_${V}_${A}.deb"
