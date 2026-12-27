# Hingeboard

Plug a monitor into a two-screen Linux phone and get a desktop: OpenDuo's own on the monitor, and the phone's two panels
as its keyboard and trackpad. Plug the phone into a computer instead, and it can be that computer's keyboard, trackpad and
drive.

Made for the Surface Duo 2 with [OpenDuo](https://github.com/Andy1210/OpenDuo) (Debian 13). Version 0.6.0.

## What you get

**On a monitor**
- OpenDuo's desktop: windows, taskbar, app menu, notifications. Hingeboard adds nothing on top of it.
- New windows open on the monitor, and the pointer starts there.
- A picture of what the phone's camera sees, on the keyboard's panel beside the lens, while a program uses it.
- 13 backgrounds of our own, 3840x2160, in `/usr/share/backgrounds/hingeboard` (`desktop/wallpapers.mjs` draws them).
  16 photos in 4K: `desktop/photos.sh` fetches them.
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

Download `hingeboard_*_arm64.deb` from the [latest release](https://github.com/brysonwf/hingeboard/releases/latest), then on the
phone:

    sudo apt install ./hingeboard_*_arm64.deb

Or build it on the phone: `sudo apt install cargo libgtk-4-dev libgtk4-layer-shell-dev pkg-config`, then
`sh packaging/build-deb.sh`; the package is in `dist/`.

Plug in a monitor and the keyboard and trackpad come up. To remove it:
`sudo apt remove hingeboard`.

**What the phone needs**
- *A monitor:* video over USB-C is not in OpenDuo's own kernel yet. The patches are in
  [Doorman's repository](https://github.com/brysonwf/doorman/tree/main/tools/kernel/patches/wip/dp).
- *OpenDuo's interface* has to stay on the monitor while the panels are Hingeboard's: it looks for
  `/etc/hingeboard/openduo-desktop`, which the package brings. OpenDuo itself does not know that file yet.
- *A computer's keyboard and trackpad:* the kernel's USB HID gadget (`usb_f_hid`).

**Known problem:** if the phone does a full restart while a USB-C monitor is plugged in, the monitor can stay dark until you
unplug the cable and plug it in again.

## Settings

| File | What it sets |
|---|---|
| `/etc/hingeboard.conf` | the user (`HB_USER`) and which panel is which; the defaults are the Duo 2's, see `session/hingeboard-user` |
| `~/.config/hingeboard/trackpad.conf` | `speed` (0.3 to 3), `phone_speed`, `natural`, `tap_drag`, `three_finger_drag`, `system_accel`, `device` |

With a monitor, and as `hingeboard-trackpad`, the trackpad is a real touchpad and the compositor decides how it feels: the
speed, scrolling and dragging settings of `trackpad.conf` do nothing there (OpenDuo has its own, `touchpad_...` in
`duo-wc.conf`). `device = mouse` in `trackpad.conf` takes Hingeboard's own gestures and Mac-style speed curve instead, without
smooth pinch; it counts from the next start of the trackpad.

`sudo systemctl start hingeboard-trackpad` turns the right panel into a trackpad without a monitor; `stop` gives it back.

## What is where

| Folder | What |
|---|---|
| `src/` | the keyboard and trackpad (Rust, GTK 4) |
| `device/` | the only place that names a phone's hardware, and what belongs in which layer |
| `camera/` | the Camera app: all lenses, full-size photos, videos, laid out like a phone camera |
| `desktop/` | icons, the SIM card's window, backgrounds; [notes](desktop/README.md) |
| `session/`, `packaging/` | what starts it all, and the package |
| `tools/` | tests without hands or a computer: `gesture-e2e.py`, `usb-e2e.py` |
| [`RUST.md`](RUST.md) | development notes |
| [`docs/first-version.md`](docs/first-version.md) | Hingeboard 0.1 for the first Surface Duo; its files are the ones at the top level |

The MATE desktop and the dock that Hingeboard had until 0.5.1 are in the history of this repository.

## License

GPL-2.0-or-later (see [LICENSE](LICENSE); each file has an SPDX line).

Written by Claude (Anthropic's AI) working on the phone end to end, with Bryson directing and testing.
