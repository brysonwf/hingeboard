#!/bin/sh
# SPDX-License-Identifier: GPL-2.0-or-later
# The package, a keyboard and a trackpad and no desktop: builds one around a stand-in program and looks inside. Needs dpkg-deb. Run: sh test/test_package.sh
cd "$(dirname "$0")/.." || exit 1
R=$(mktemp -d); f=0
trap 'rm -rf "$R"' EXIT
t() { [ "$2" = "$3" ] && echo "ok $1" || { echo "FAIL $1: got '$2' want '$3'"; f=1; }; }
mkdir "$R/src"; cp -r . "$R/src"; printf '#!/bin/sh\n' > "$R/hb"
HB_BIN=$R/hb HB_ARCH=arm64 sh "$R/src/packaging/build-deb.sh" > /dev/null || exit 1
V=$(sed -n 's/^version = "\(.*\)"/\1/p' Cargo.toml | head -1)
dpkg-deb -R "$R/src/dist/hingeboard_${V}_arm64.deb" "$R/x" || exit 1
t "no MATE or X11 desktop asked for" "$(dpkg-deb -f "$R/src/dist/hingeboard_${V}_arm64.deb" Depends Recommends |
	grep -oiE 'mate-[a-z-]+|marco|caja|xscreensaver[a-z-]*|xwayland|xauth|python3-xlib|gir1.2-(wnck|gtk)-3.0|mint-y-icons|arc-theme')" ""
t "none of it inside" "$(cd "$R/x" && find . | grep -E 'mate|hbdock|hbstart|hingeboard-(dock|start|env)$|screensaver')" ""
t "no desktop parts" "$(cd "$R/x" && find . | grep -E 'backgrounds|icons|autostart|tmpfiles|etc/|openduo|hingeboard-(ring|monitor|notice|dark|sim)')" ""
t "the user's own service" "$(cd "$R/x" && ls usr/lib/systemd/user)" hingeboard-desk.service
t "nothing starts by itself" "$(cd "$R/x" && grep -rl 'WantedBy' usr/lib; grep -c 'enable' DEBIAN/postinst)" 0
t "nothing touches the USB-C port" "$(cd "$R/x" && grep -rliE 'ucsi|0x10003' usr DEBIAN)" ""
t "the camera's font and drawing library" "$(dpkg-deb -f "$R/src/dist/hingeboard_${V}_arm64.deb" Depends | grep -owE 'fonts-inter|python3-gi-cairo' | wc -l)" 2
t "the taskbar is OpenDuo's own" "$(cd "$R/x" && find . | grep -i taskbar)" ""
t "an update from 0.7 takes the dock's lines out" "$(grep -c 'hingeboard-taskbar --remove' "$R/x/DEBIAN/preinst")" 1
# every program of ours that a service or a script starts is in the package
for p in $(cd "$R/x" && grep -rhoE '\bhingeboard-(panels|kwin|warp|camera|photo|usb)\b' usr/bin usr/sbin \
	usr/lib/systemd usr/lib/hingeboard usr/lib/udev | sort -u); do
	[ -e "$R/x/usr/bin/$p" ] || [ -e "$R/x/usr/sbin/$p" ] || t "$p is there" missing ""
done
t "a service names no unit that is gone" "$(cd "$R/x/usr/lib/systemd" && grep -ohE 'hingeboard-[a-z]+\.service' ./*/* | sort -u |
	while read -r u; do [ -e "system/$u" ] || [ -e "user/$u" ] || echo "$u"; done)" ""
exit $f
