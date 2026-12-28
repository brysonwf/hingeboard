# Hingeboard

The keyboard and trackpad for a two-screen Linux phone. With a monitor plugged in, KDE Plasma is on the monitor and the
phone's two panels are its keyboard and trackpad. The desktop is Plasma's own; Hingeboard adds nothing to it. Plug the phone
into a computer instead, and it can be that computer's keyboard, trackpad and drive.

Made for the Surface Duo 2 (Debian 13 from [OpenDuo](https://github.com/Andy1210/OpenDuo), with Debian's KDE Plasma). Version 0.8.1 is
the last one for OpenDuo's own interface.

## What you get

**On a monitor**
- `systemctl --user start hingeboard-desk` turns the panels into the keyboard and the trackpad; `stop` gives them back.
- While a program on the monitor uses the phone's camera, its picture is on the keyboard's panel too, beside the lens: tap it
  to make it small. The program has to use the camera through PipeWire, as browsers and GNOME's camera app do.
- The pointer starts on the monitor and cannot get lost on the panels.
- New windows open on the monitor, not behind the keyboard. While the camera's picture is on that panel, a touch there can still
  bring one to it.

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

Download `hingeboard_*_arm64.deb` from the [latest release](https://github.com/brysonwf/hingeboard/releases/latest), then on the
phone:

    sudo apt install ./hingeboard_*_arm64.deb

Or build it on the phone: `sudo apt install cargo libgtk-4-dev libgtk4-layer-shell-dev pkg-config`, then
`sh packaging/build-deb.sh`; the package is in `dist/`.

With a monitor plugged in: `systemctl --user start hingeboard-desk` in the Plasma session. Nothing
starts by itself. To remove it:
`sudo apt remove hingeboard`.

**What the phone needs**
- *A monitor:* video over USB-C is not in OpenDuo's own kernel yet. The patches are in
  [Doorman's repository](https://github.com/brysonwf/doorman/tree/main/tools/kernel/patches/wip/dp).
- *KDE Plasma 6* on Wayland, from Debian.
- *A computer's keyboard and trackpad:* the kernel's USB HID gadget (`usb_f_hid`).

**Known problem:** if the phone does a full restart while a USB-C monitor is plugged in, the monitor can stay dark until you
unplug the cable and plug it in again.

## Settings

| File | What it sets |
|---|---|
| `/etc/hingeboard.conf` | the user (`HB_USER`) and which panel is which; the defaults are the Duo 2's, see `session/hingeboard-user` |
| `~/.config/hingeboard/trackpad.conf` | `speed` (0.3 to 3), `phone_speed`, `natural`, `tap_drag`, `three_finger_drag`, `system_accel`, `device` |

With a monitor, and as `hingeboard-trackpad`, the trackpad is a real touchpad: its speed, tapping and scrolling are in Plasma's
System Settings > Touchpad (Hingeboard only sets natural scrolling, once), and those of `trackpad.conf` do nothing there.
`device = mouse` in `trackpad.conf` takes Hingeboard's own gestures and Mac-style speed curve instead, without smooth
pinch; it counts from the next start of the trackpad.

`sudo systemctl start hingeboard-trackpad` turns the right panel into a trackpad without a monitor; `stop` gives it back.

## What is where

| Folder | What |
|---|---|
| `src/` | the keyboard and trackpad (Rust, GTK 4) |
| `device/` | the only place that names a phone's hardware, and what belongs in which layer |
| `camera/` | the Camera app: all lenses, full-size photos, videos, laid out like a phone camera |
| `session/`, `packaging/` | what starts it all, and the package |
| `tools/` | tests without hands or a computer: `gesture-e2e.py`, `usb-e2e.py` |
| [`RUST.md`](RUST.md) | development notes |
| [`docs/first-version.md`](docs/first-version.md) | Hingeboard 0.1 for the first Surface Duo; its files are the ones at the top level |

The desktop parts that Hingeboard had until 0.8.1 (icons, backgrounds, the SIM card's window; before that a MATE desktop) are in
this repository's history.

## License

GPL-2.0-or-later (see [LICENSE](LICENSE); each file has an SPDX line).

Written by Claude (Anthropic's AI) working on the phone end to end, with Bryson directing and testing.
