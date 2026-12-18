#!/bin/sh
# SPDX-License-Identifier: GPL-2.0-or-later
# Install Hingeboard into a root filesystem: the running system (default) or a mounted one (ROOT=/mnt/root). Run as
# root; idempotent. The small config files (udev rule, launchers, doas rule, labwc and LXQt settings) are written here.
# usage: [ROOT=/] [HB_USER=user] sh install.sh [--no-desktop]
#   --no-desktop  only the keyboard, touchpad, dictation and dock watcher (no labwc + LXQt laptop session)
set -e
R=${ROOT:-}; U=${HB_USER:-user}; S=$(dirname "$(readlink -f "$0")")
DESKTOP=1; [ "$1" = --no-desktop ] && DESKTOP=0
# writes a new file then renames it into place: a running program or script (the keyboard, the dock watcher) keeps
# its old copy instead of "Text file busy" or reading a half-written script
put() { mkdir -p "$(dirname "$R$1")"; cat > "$R$1.hbnew"; chmod "${2:-644}" "$R$1.hbnew"; mv -f "$R$1.hbnew" "$R$1"; }

# the keyboard itself is the Rust build: from the package (packaging/build-deb.sh puts it next to this script) or
# installed by hand (cargo build --release; install -m755 target/release/hingeboard /usr/local/bin)
if [ -x "$S/hingeboard" ]; then put /usr/local/bin/hingeboard 755 < "$S/hingeboard"; fi
for f in hingeboard-touchpad.py hingeboard-session hingeboard-status; do
	tr -d '\r' < "$S/$f" | put /usr/local/bin/$f 755
done
# the keyboard and touchpad create virtual input devices: /dev/uinput for the input group (the session user is in it)
echo 'KERNEL=="uinput", SUBSYSTEM=="misc", GROUP="input", MODE="0660", OPTIONS+="static_node=uinput"' |
	put /etc/udev/rules.d/70-hingeboard-uinput.rules
false && put /etc/xdg/autostart/hingeboard-dock-watch.desktop <<EOF
[Desktop Entry]
Type=Application
Name=Hingeboard dock watcher
Comment=USB-C dock plugged in -> keyboard mode, unplugged -> phone mode
Exec=/usr/local/bin/hingeboard-dock-watch
NoDisplay=true
X-GNOME-Autostart-enabled=true
OnlyShowIn=Phosh;GNOME;
EOF
echo "installed: keyboard, touchpad, display modes, dictation, dock watcher"
[ $DESKTOP = 1 ] || exit 0

# the laptop session: the app launcher switches to it, Exit on the keyboard switches back
put /usr/local/share/applications/hingeboard.desktop <<EOF
[Desktop Entry]
Type=Application
Name=Hingeboard
Comment=Laptop mode: landscape desktop + touchpad on one screen, the keyboard on the other; Exit comes back
Exec=@SU@ /usr/local/bin/hingeboard-session desktop
Icon=input-keyboard
Categories=Utility;Accessibility;
X-Purism-FormFactor=Workstation;Mobile;
EOF
put /usr/share/wayland-sessions/hingeboard-desktop.desktop <<EOF
[Desktop Entry]
Name=Hingeboard Desktop
Comment=Laptop mode: landscape desktop + permanent keyboard (labwc + LXQt)
Exec=/usr/local/bin/hingeboard-session run
Type=Application
EOF
# Surface Duo 2 on OpenDuo: the desktop is a system service in place of duo-wc's (Conflicts= stops the other)
if [ -f "$R/etc/systemd/system/duo-wc.service" ] || [ -f "$R/lib/systemd/system/duo-wc.service" ]; then
	UID_=$(awk -F: -v u="$U" '$1 == u { print $3 }' "$R/etc/passwd")
	put /etc/systemd/system/hingeboard-desktop.service <<EOF
[Unit]
Description=Hingeboard laptop desktop (labwc + LXQt; replaces duo-wc while it runs)
Conflicts=duo-wc.service
Requires=seatd.service
After=seatd.service duo2-touchd.service systemd-user-sessions.service duo-wc.service

[Service]
User=$U
PAMName=login
Environment=XDG_RUNTIME_DIR=/run/user/$UID_
Environment=LIBSEAT_BACKEND=seatd
Environment=XDG_SESSION_TYPE=wayland
ExecStart=/usr/local/bin/hingeboard-session run
# stopped for the phone (Conflicts=): labwc ends on SIGTERM, a normal end
SuccessExitStatus=1 SIGTERM
# back to the phone however the desktop ends (Exit, a crash)
ExecStopPost=/bin/sh -c 'systemctl is-active --quiet duo-wc.service || systemctl start --no-block duo-wc.service'
EOF
	SUDO_ONLY=1
	# a monitor plugged in -> Hingeboard's desktop on it; unplugged -> the phone
	tr -d '\r' < "$S/hingeboard-dock-watch" | put /usr/local/bin/hingeboard-dock-watch 755
	put /etc/systemd/system/hingeboard-dock-watch.service <<EOF
[Unit]
Description=Hingeboard dock watcher (monitor plugged in -> Hingeboard desktop; unplugged -> phone)
After=duo-wc.service

[Service]
ExecStart=/usr/local/bin/hingeboard-dock-watch
Restart=always
RestartSec=5

[Install]
WantedBy=multi-user.target
EOF
	printf '%s ALL=(root) NOPASSWD: /usr/local/bin/hingeboard-session desktop, /usr/local/bin/hingeboard-session phone\n' "$U" |
		put /etc/sudoers.d/hingeboard-session 440
fi
# the session user may switch sessions as root without a password - only these two commands
DOAS_RULES="permit nopass $U as root cmd /usr/local/bin/hingeboard-session args desktop
permit nopass $U as root cmd /usr/local/bin/hingeboard-session args phone"
if [ -n "${SUDO_ONLY:-}" ]; then
	sed -i "s|@SU@|sudo -n|" "$R/usr/local/share/applications/hingeboard.desktop"
elif [ -x "$R/sbin/apk" ] || [ -x "$R/usr/bin/apk" ]; then
	sed -i "s|@SU@|doas|" "$R/usr/local/share/applications/hingeboard.desktop"          # Alpine / postmarketOS: doas reads /etc/doas.d
	printf '%s\n' "$DOAS_RULES" | put /etc/doas.d/hingeboard-session.conf
else                                                               # Debian's opendoas: only /etc/doas.conf
	sed -i "s|@SU@|doas|" "$R/usr/local/share/applications/hingeboard.desktop"
	grep -qs 'hingeboard-session args desktop' "$R/etc/doas.conf" || printf '%s\n' "$DOAS_RULES" >> "$R/etc/doas.conf"
	chmod 0400 "$R/etc/doas.conf"
fi
# labwc: a TEMPLATE - hingeboard-session fills in the keyboard screen and its touchscreen for the current layout
# and runs labwc with that config dir. A full-screen magnifier that follows the pointer (pinch on the touchpad =
# Super+= / Super+-); the keyboard screen's touch as a touchscreen (no mouse emulation: taps on the keyboard must not
# move the pointer there)
put /usr/local/share/hingeboard/labwc/rc.xml <<EOF
<?xml version="1.0"?>
<labwc_config>
  <core><gap>0</gap></core>
  <theme>
    <cornerRadius>6</cornerRadius>
    <font place="ActiveWindow" name="sans" size="11" />
    <font place="MenuItem" name="sans" size="11" />
  </theme>
  <placement><policy>cascade</policy></placement>
  <magnifier>
    <width>-1</width><height>-1</height><initScale>1.5</initScale><increment>0.25</increment><useFilter>true</useFilter>
  </magnifier>
  <keyboard>
    <default />
    <keybind key="W-equal"><action name="ZoomIn" /></keybind>
    <keybind key="W-minus"><action name="ZoomOut" /></keybind>
    <keybind key="W-0"><action name="ToggleMagnify" /></keybind>
    <!-- hingeboard-session sends this once the monitor is set up: the pointer to the monitor's centre -->
    <keybind key="W-A-F12"><action name="FocusOutput" output="@WARP_OUT@" /></keybind>
  </keyboard>
  <touch deviceName="@KB_TOUCH@" mapToOutput="@KB_OUT@" mouseEmulation="no" />
  <touch deviceName="@DESK_TOUCH@" mapToOutput="@DESK_OUT@" mouseEmulation="no" />
  <windowRules>
    <!-- the TV mirror (hingeboard-session screens) is not a window to switch to -->
    <windowRule identifier="at.yrlf.wl_mirror" skipTaskbar="yes" skipWindowSwitcher="yes" />
  </windowRules>
</labwc_config>
EOF

# per-user desktop: Downloads on the desktop, dark LXQt with real icons, a taskbar on the desktop screen, a battery
# icon without power actions (a suspend would end the session)
H=$R/home/$U
IDS=$(awk -F: -v u="$U" '$1 == u { print $3 ":" $4 }' "$R/etc/passwd")
[ -n "$IDS" ] || { echo "no user $U in $R/etc/passwd (set HB_USER)"; exit 1; }
mkdir -p $H/Desktop $H/Downloads $H/.config/pcmanfm-qt/lxqt $H/.config/lxqt
ln -sfn /home/$U/Downloads $H/Desktop/Downloads
C=$H/.config/pcmanfm-qt/lxqt/settings.conf
grep -q '^DesktopShortcuts' $C 2>/dev/null ||
	printf '[Desktop]\nDesktopShortcuts=Home, Trash, Computer, Network\nWallpaperMode=stretch\nBgColor=#1f4f3a\n' >> $C
# icons: Papirus (flat, every app and folder in one style, close to Windows 11; Bryson 2026-12-18: "all uniform kind
# of resembled windows"), else Breeze
IT=breeze-dark; [ -f $R/usr/share/icons/Papirus-Dark/index.theme ] && IT=Papirus-Dark
cat > $H/.config/lxqt/lxqt.conf <<EOF
[General]
__userfile__=true
icon_theme=$IT
theme=dark

[Qt]
style=Fusion

[Palette]
window_color=#202226
base_color=#17191c
alt_base_color=#202226
button_color=#2a2d32
window_text_color=#e8e8e8
text_color=#e8e8e8
button_text_color=#e8e8e8
highlight_color=#3d7ad6
highlighted_text_color=#ffffff
link_color=#6aa6ff
link_visited_color=#b08cff
EOF
# notifications pop up in the bottom-right corner over the taskbar, as on Windows
printf '[General]\n__userfile__=true\nplacement=bottom-right\n' > $H/.config/lxqt/notifications.conf
printf '[General]\n__userfile__=true\nenableBatteryWatcher=true\npowerLowAction=0\nenableIdlenessWatcher=false\nenableLidWatcher=false\nshowIcon=true\nuseThemeIcons=true\n' > $H/.config/lxqt/lxqt-powermanagement.conf
cat > $H/.config/lxqt/panel.conf <<EOF
[General]
__userfile__=true

[panel1]
alignment=-1
animation-duration=0
desktop=1
hidable=false
iconSize=24
lineCount=1
lockPanel=true
panelSize=40
plugins=fancymenu,quicklaunch,taskbar,statusnotifier,cell,wifi,mount,volume,worldclock,showdesktop
position=Bottom
reserve-space=true
screen-name=${HINGEBOARD_OTHER:-DSI-2}
width=100
width-percent=true

[fancymenu]
type=fancymenu
ownIcon=true
icon=/usr/share/icons/breeze-dark/actions/22/application-menu.svg

[quicklaunch]
type=quicklaunch
alignment=Left
apps\\1\\desktop=/usr/share/applications/pcmanfm-qt.desktop
apps\\2\\desktop=/usr/share/applications/foot.desktop
apps\\3\\desktop=/usr/share/applications/org.gnome.Epiphany.desktop
apps\\size=3

[taskbar]
type=taskbar
buttonStyle=IconText
buttonWidth=200
groupingEnabled=false

[statusnotifier]
type=statusnotifier

[wifi]
type=customcommand
command=hingeboard-status wifi
outputImage=true
click=hingeboard --status wifi
repeat=true
repeatTimer=20

[cell]
type=customcommand
command=hingeboard-status cell
outputImage=true
click=hingeboard --status cell
repeat=true
repeatTimer=20


[mount]
type=mount

[volume]
type=volume

[worldclock]
type=worldclock

[showdesktop]
type=showdesktop
EOF
chown -R "$IDS" $H/Desktop $H/Downloads $H/.config/pcmanfm-qt $H/.config/lxqt
echo "installed: laptop session for $U"
