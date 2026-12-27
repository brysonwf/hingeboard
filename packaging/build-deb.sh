#!/bin/sh
# SPDX-License-Identifier: GPL-2.0-or-later
# Builds Hingeboard as ONE package: the keyboard and trackpad (Rust), the MATE desktop for the monitor with its dock, icons
# and screensaver, and the services that bring them up when a monitor is plugged in. Everything it needs is a dependency.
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

put 755 usr/bin "$HB_BIN" session/hingeboard-panels session/hingeboard-monitor session/hingeboard-ring session/hingeboard-env session/hingeboard-mate \
	session/hingeboard-mate-setup session/hingeboard-warp session/hingeboard-dark session/hingeboard-camera session/hingeboard-notice \
	dock/hingeboard-dock dock/hingeboard-start desktop/hingeboard-sim camera/hingeboard-photo
put 755 usr/sbin packaging/hingeboard-usb packaging/hingeboard-openduo
put 644 usr/lib/tmpfiles.d packaging/tmpfiles/hingeboard.conf
put 644 usr/share/wireplumber/wireplumber.conf.d device/surface-duo2/60-hingeboard-cameras.conf
put 644 usr/share/hingeboard device/surface-duo2/device.ini
put 644 usr/lib/hingeboard session/hingeboard-user
put 755 usr/lib/hingeboard/bin session/bin/snapshot
put 644 usr/lib/hingeboard/dock/hbdock dock/hbdock/*.py
put 644 usr/lib/hingeboard/dock/hbstart dock/hbstart/*.py
put 755 usr/lib/hingeboard/phone session/phone/phone-app
for app in doorman-window porchlight; do ln -s phone-app "$D/usr/lib/hingeboard/phone/$app"; done
put 644 usr/lib/hingeboard/camera/hbphoto camera/hbphoto/*.py
put 644 usr/lib/hingeboard/dock/wallpaper dock/wallpaper/*
put 644 usr/lib/systemd/system packaging/systemd/*.service
put 644 usr/lib/udev/rules.d packaging/udev/*.rules
put 644 usr/share/icons/Hingeboard desktop/icons/Hingeboard/index.theme
put 644 usr/share/icons/Hingeboard/scalable desktop/icons/Hingeboard/scalable/*.svg
put 644 usr/share/mate-background-properties dock/hingeboard-backgrounds.xml
put 644 usr/share/applications/screensavers desktop/hingeboard-matrix.desktop desktop/hingeboard-photos.desktop
put 644 usr/share/applications desktop/settings/*.desktop
put 644 usr/share/doc/hingeboard README.md
install -d "$D/etc/hingeboard"
: > "$D/etc/hingeboard/openduo-desktop" # the monitor's desktop is OpenDuo's own; delete it for MATE
install -m 644 LICENSE "$D/usr/share/doc/hingeboard/copyright"

mkdir "$D/DEBIAN"
cat > "$D/DEBIAN/control" <<CTL
Package: hingeboard
Version: $V
Architecture: $A
Maintainer: brysonwf <10244083+brysonwf@users.noreply.github.com>
Section: x11
Priority: optional
Depends: libgtk-4-1, libgtk4-layer-shell0, python3, python3-evdev, python3-gi, python3-gi-cairo, python3-xlib,
 gir1.2-gtk-3.0, gir1.2-gtk-4.0, gir1.2-gtk4layershell-1.0, gir1.2-gstreamer-1.0, gstreamer1.0-gtk4, gstreamer1.0-pipewire,
 gstreamer1.0-libcamera, gstreamer1.0-plugins-good, gstreamer1.0-plugins-bad,
 gir1.2-adw-1, gir1.2-wnck-3.0, gir1.2-dbusmenu-gtk3-0.4, xwayland, xauth,
 mate-session-manager, marco, caja, mate-settings-daemon, mate-control-center, mate-polkit, mate-terminal,
 mate-notification-daemon, mate-screensaver, xscreensaver-data, xscreensaver-gl, mint-y-icons, arc-theme, fonts-inter
Recommends: libglib2.0-bin, umtp-responder, modemmanager, firefox-esr | www-browser, gnome-calendar, gnome-clocks
Homepage: https://github.com/brysonwf/hingeboard
Description: desktop on the monitor for two-screen Linux phones
 Plug a monitor into the phone and a full MATE desktop with a dock opens on it; the
 phone's two panels become its keyboard and a multitouch trackpad. Plugged into a
 computer, the phone can be that computer's keyboard, trackpad and drive.
 Made for OpenDuo on the Surface Duo 2.
CTL
echo /etc/hingeboard/openduo-desktop > "$D/DEBIAN/conffiles" # deleted by the owner = stays deleted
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
if [ -d /run/systemd/system ]; then
	systemd-tmpfiles --create hingeboard.conf || true
	systemctl daemon-reload
	udevadm control --reload
	udevadm trigger --subsystem-match=misc --sysname-match=uinput || true
fi
systemctl enable --quiet hingeboard-monitor.service # a monitor plugged in brings the desktop up
PI
cat > "$D/DEBIAN/prerm" <<'PR'
#!/bin/sh
[ "$1" = remove ] || exit 0
systemctl disable --now --quiet hingeboard-monitor.service hingeboard-desk.service hingeboard-mate.service hingeboard-trackpad.service 2> /dev/null || true
PR
cat > "$D/DEBIAN/postrm" <<'PO'
#!/bin/sh
[ ! -d /run/systemd/system ] || systemctl daemon-reload
PO
chmod 755 "$D"/DEBIAN/p*
mkdir -p dist
dpkg-deb --root-owner-group --build "$D" "dist/hingeboard_${V}_${A}.deb"
