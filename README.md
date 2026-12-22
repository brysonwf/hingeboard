# Hingeboard

Plug a monitor into a two-screen Linux phone and get a desktop: MATE with a dock on the monitor, and the phone's two panels as
its keyboard and a multitouch trackpad. Plug the phone into a computer instead, and it can be that computer's keyboard,
trackpad and drive.

## Set it up (Surface Duo 2 with [OpenDuo](https://github.com/OpenDuo))

1. Get `hingeboard_<version>_arm64.deb`, or build it on the phone: `sh packaging/build-deb.sh`.
2. `sudo apt install ./hingeboard_<version>_arm64.deb` - this brings MATE, the icons and the fonts along.
3. Plug in a monitor. The desktop opens on it; unplug it and the phone is a phone again.

For a computer: plug the phone into it and tap **Trackpad** in the phone's quick menu. Settings for other phones (which panel is
which) go into `/etc/hingeboard.conf`, see `session/hingeboard-user`. To remove it all: `sudo apt remove hingeboard`.

## The first version (Surface Duo 1, postmarketOS)

Laptop mode for a two-screen phone. One screen becomes a permanent on-screen keyboard; the other becomes the
desktop, driven like a laptop: its touchscreen turns into a touchpad (relative pointer, tap to click, two-finger
scroll, pinch to zoom).

Built for the Microsoft Surface Duo (first generation) running mainline Linux with postmarketOS and Phosh. Screen
names and touch devices are settings, so other dual-screen devices can use it.

**Hingeboard 0.2 (Rust) on the Surface Duo 2** ([OpenDuo](https://github.com/OpenDuo), Debian 13): the keyboard is
rewritten in Rust (`src/`, same design), and the laptop session runs as before: labwc + LXQt (file icons on the
desktop, the menu bar at the bottom, apps in windows) with the keyboard on one screen and the touchpad on the other.
Build `cargo build --release`, install the binary to /usr/local/bin and run `sh session/install.sh` (root,
`HB_USER=<user>`); "Hingeboard" in the app grid switches to the desktop, Exit on the keyboard switches back.
Status and what is left: [RUST.md](RUST.md).

## What it does

- **Keyboard** (`hingeboard`): a full-screen GTK4 layer-shell overlay on one screen, drawn for laptop posture (hinge
  at the top). It never takes keyboard focus; keys go to the app on the other screen (or an HDMI display) through a
  virtual keyboard.
  - Standard laptop layout, latching Shift / Ctrl / Alt / Super, Caps Lock, hold to repeat.
  - Gamepad mode: D-pad, A B X Y, L R, Select / Start as a virtual gamepad, multi-touch.
  - Microphone key: offline dictation with Vosk (`hingeboard-dictate.py`); nothing leaves the device.
  - Exit puts both screens back to phone mode.
- **Display modes** (`hingeboard-display-mode keyboard|phone`): while the keyboard runs, the other screen becomes
  Phosh's primary display in landscape.
- **Touchpad** (`hingeboard-touchpad.py`): grabs one screen's touchscreen and drives a virtual mouse.
  - 1 finger: move, tap = click, tap + hold + move = drag. 2 fingers: tap = right click, move = scroll,
    pinch = zoom.
- **Laptop session** (`hingeboard-session desktop|phone`): switches the whole graphical session between Phosh and a
  labwc + LXQt desktop (keyboard on one screen, landscape desktop and touchpad on the other). The "Hingeboard"
  app launcher starts it; Exit on the keyboard comes back.
- **Swap and flip** (laptop session): two keyboard buttons. Swap moves the keyboard to the other screen and the
  desktop to this one; flip turns both upside down. The choice is remembered (`~/.config/hingeboard/layout`).
- **TV / monitor** (laptop session): an external display mirrors the desktop screen by default. A screens button
  appears on the keyboard while one is connected; it switches to **TV only**, where the phone's desktop screen turns
  off and stays a touchpad, and the desktop and pointer live on the TV alone (and back).
- **Dock watcher** (`hingeboard-dock-watch`): plugging in a USB-C dock (DisplayPort / HDMI) while in Phosh switches
  to the laptop session.

## Requirements

postmarketOS (Alpine) with Phosh. Packages:

    apk add py3-gobject3 py3-cairo py3-evdev gtk4-layer-shell wlr-randr doas
    apk add labwc lxqt-panel pcmanfm-qt lxqt-powermanagement breeze-icons wl-mirror   # laptop session
    apk add py3-vosk-api vosk-model-small-en-us                                # dictation (optional)

Debian (trixie or newer, tested with Plasma Mobile on the Surface Duo):

    apt install python3-gi python3-gi-cairo python3-cairo python3-evdev gir1.2-gtk-4.0 \
        gir1.2-gtk4layershell-1.0 libgtk4-layer-shell0 wlr-randr opendoas
    apt install labwc lxqt-panel pcmanfm-qt wl-mirror                          # laptop session

(The keyboard preloads gtk4-layer-shell itself; on Debian the library is in the multiarch directory.)

The session user must be in the `input` group (the udev rule gives it `/dev/uinput`). On the Surface Duo the
touchscreens come from iptsd (multitouch) and the Duo's touch driver.

## Install

On the device, as root:

    sh install.sh                 # everything
    sh install.sh --no-desktop    # keyboard, touchpad and dock watcher only

Into a mounted root from another system: `ROOT=/mnt/root sh install.sh`. The session user defaults to `user`
(postmarketOS's default); set `HB_USER=name` otherwise. `hingeboard-session` restarts tinydm and ends that user's
processes when it switches sessions.

The programs go to `/usr/local/bin`; `install.sh` writes the small configuration files itself (uinput udev rule,
app launcher, dock-watcher autostart, session entry, doas rule, labwc and LXQt settings). Repository contents:

| File | What it is |
|---|---|
| `hingeboard` | the keyboard (Python, GTK4 layer-shell) |
| `hingeboard-touchpad.py` | touchscreen to touchpad |
| `hingeboard-display-mode` | phone / keyboard display layout (Phosh) |
| `hingeboard-dictate.py` | offline dictation for the microphone key |
| `hingeboard-dock-watch` | dock plugged in = keyboard mode |
| `hingeboard-session` | the laptop session: switch, start, layout (swap / flip), external display |
| `install.sh`, `README.md`, `LICENSE` | |

## Settings

Environment variables for `hingeboard` (defaults are the Surface Duo's):

| Variable | Default | Meaning |
|---|---|---|
| `HINGEBOARD_OUTPUT` | `DSI-1` | the keyboard screen |
| `HINGEBOARD_OTHER` | `DSI-2` | the screen that becomes the desktop |
| `HINGEBOARD_OTHER_TOUCH` | `045E:0C01` | that screen's touchscreen (vendor:product) |
| `HINGEBOARD_ROTATE` | `90` | 0 = portrait, 90 = laptop posture |
| `HINGEBOARD_MODE` | `keys` | start in `keys` or `pad` (gamepad) mode |
| `HINGEBOARD_TOP_PAD` | `0.14` | free space above the keys (fraction of the screen) |
| `HINGEBOARD_GAP` | `3.5` | space around each key (logical px) |
| `HINGEBOARD_WINDOWS` | off | show a row of open windows on the keyboard |
| `HINGEBOARD_DISPLAY_TRANSFORM` | `3` | rotation of the desktop screen in keyboard mode (3 = 270) |
| `HINGEBOARD_DEBUG` | off | print every touch and its hit test |

`hingeboard-touchpad.py --help` lists the touchpad's options (device, rotation, gain, zoom style).

The laptop session treats `HINGEBOARD_OUTPUT` / `HINGEBOARD_OTHER` as screens A and B (the keyboard starts on A)
and their touchscreens as `HINGEBOARD_KB_TOUCH` (default `IPTSD Virtual Touchscreen 045E:0C02`) and
`HINGEBOARD_OTHER_TOUCH_NAME` (default `IPTSD Virtual Touchscreen 045E:0C01`); swap and flip work from those.

## License

GPL-2.0-or-later (see [LICENSE](LICENSE) for the GPL version 2 text; each file has an SPDX line).

## How this was made

Written by Claude (Anthropic's AI) working on the phone end to end, with Bryson directing and testing.

## The phone as a computer's keyboard and trackpad

Plugged into a computer by USB, the keyboard's top row gets a laptop button. **Peripheral** (the laptop lit): both panels
are the computer's, a USB keyboard on one and a USB touchpad on the other; nothing to install there. Windows 10 and later
and Linux get the fingers themselves (a Precision Touchpad: their own scrolling, pinch and three-finger swipes); a computer
that does not ask for them, a Mac for one, gets a mouse driven by Hingeboard's gestures. **Owner** (tap it again, or unplug): the phone has its screens back.

With `USB_FILES=/home/NAME` the computer also shows that folder by itself, the way an Android phone's files appear (MTP, by
uMTP-Responder; Windows and Linux have it built in, a Mac needs an app). Hidden files are not shown, and the folder is gone
with Owner or when unplugged.

It needs the kernel's HID gadget (`usb_f_hid`); `packaging/hingeboard-usb on` adds the keyboard and the mouse to the phone's USB
gadget, and `HINGEBOARD_USB=/run/hingeboard-usb` sends Hingeboard's keys and pointer there.
`tools/usb-e2e.py` tests it without a computer (`dummy_hcd`, a USB cable from the phone to itself).
