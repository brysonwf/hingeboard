# Hingeboard

Plug a monitor into a two-screen Linux phone and get a desktop: MATE with a dock on the monitor, and the phone's two panels
as its keyboard and trackpad. Plug the phone into a computer instead, and it can be that computer's keyboard, trackpad and
drive.

Made for the Surface Duo 2 with [OpenDuo](https://github.com/Andy1210/OpenDuo) (Debian 13). Version 0.3.1.

## What you get

**On a monitor**
- A stock MATE desktop, full screen, with its normal windows and settings.
- A glass dock (right-click an icon for its own menu, Start for the dock's settings): programs you pin and programs that run, a Start menu that also finds files, a tray, a bell with past
  notifications, the stock calendar and clocks, and Bluetooth, Wi-Fi, mobile, sound and battery each with its own icon and menu.
- The dock has four groups: the hard drive and Start, programs, settings, Downloads and Trash. The gear shows the settings icons over the programs. The desktop's background changes every 15 minutes through 13 designs of our own (`dock/tools/wallpapers.mjs`); right-click the bar for the time. Drag any icon elsewhere, across groups too; right-click the bar, "Put Icons Back in Order", undoes it.
- Bluetooth devices, and a sign while the microphone or camera is in use, on the right side of the dock.
- Drives, the SIM card and the trash as icons on the desktop.
- Unplug the monitor and the phone is a phone again.

**On the phone's panels**
- Keyboard: a full laptop layout, with a gamepad mode, and a microphone key that types what you say (whisper.cpp, on the phone).
- Trackpad: tap, drag, two-finger scroll with a glide, pinch to zoom, two- and three-finger taps for right and middle click.

**On a computer, by USB**
- The laptop button on the keyboard makes both panels the computer's keyboard and touchpad. Nothing to install there.
- Windows 10 or later and Linux see a real multitouch touchpad. A Mac gets a mouse with Hingeboard's own gestures.
- With `USB_FILES=/home/NAME` the computer also sees that folder, as it sees an Android phone's files (a Mac needs an app
  for that). Hidden files are not shown.
- Tap the button again, or unplug, and the phone has its screens back.

## Install

There is no ready-made package of this version yet; build it on the phone:

    sudo apt install cargo libgtk-4-dev libgtk4-layer-shell-dev pkg-config
    sh packaging/build-deb.sh
    sudo apt install ./dist/hingeboard_*_arm64.deb

This brings MATE, the icons and the fonts along. Plug in a monitor and the desktop opens on it. To remove it:
`sudo apt remove hingeboard`.

**What the phone needs**
- *A monitor:* video over USB-C is not in OpenDuo's own kernel yet. The patches are in
  [Doorman's repository](https://github.com/brysonwf/doorman/tree/main/tools/kernel/patches/wip/dp).
- *OpenDuo's interface* has to make room for the desktop: two small patches, in `desktop/openduo/`.
- *A computer's keyboard and trackpad:* the kernel's USB HID gadget (`usb_f_hid`).

**Known problem:** if the phone does a full restart while a USB-C monitor is plugged in, the monitor can stay dark until you
unplug the cable and plug it in again.

## Settings

| File | What it sets |
|---|---|
| `/etc/hingeboard.conf` | the user (`HB_USER`) and which panel is which; the defaults are the Duo 2's, see `session/hingeboard-user` |
| `~/.config/hingeboard/trackpad.conf` | `speed` (0.3 to 3), `phone_speed`, `natural`, `tap_drag`, `three_finger_drag`, `system_accel`, `device` |
| `~/.config/hingeboard/dock.json` | the pinned programs, the order, size and zoom (the dock writes it) |

`sudo systemctl start hingeboard-trackpad` turns the right panel into a trackpad without a monitor; `stop` gives it back.

## What is where

| Folder | What |
|---|---|
| `src/` | the keyboard and trackpad (Rust, GTK 4) |
| `dock/` | the dock (Python, GTK 3) |
| `desktop/` | icons, the SIM card, the screensaver, the OpenDuo patches; [notes](desktop/README.md) |
| `session/`, `packaging/` | what starts it all, and the package |
| `tools/` | tests without hands or a computer: `gesture-e2e.py`, `usb-e2e.py` |
| [`RUST.md`](RUST.md) | development notes |
| [`docs/first-version.md`](docs/first-version.md) | Hingeboard 0.1 for the first Surface Duo; its files are the ones at the top level |

## License

GPL-2.0-or-later (see [LICENSE](LICENSE); each file has an SPDX line).

Written by Claude (Anthropic's AI) working on the phone end to end, with Bryson directing and testing.
