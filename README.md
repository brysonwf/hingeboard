# Hingeboard

Turns the two screens of a Linux phone into a keyboard and a trackpad for the monitor you plug in. The desktop on the monitor is
KDE Plasma's own; Hingeboard adds nothing to it.

![The keyboard as it is on the phone's right screen](docs/keyboard.png)

Made for one phone, the Surface Duo 2 with [OpenDuo](https://github.com/Andy1210/OpenDuo) (Debian 13) and Debian's KDE Plasma 6.
This page describes version 0.9.2, the [newest release](https://github.com/brysonwf/hingeboard/releases/latest). Release 0.4.0 is a much older
program with a desktop of its own.

## What it does

- **Keyboard** on the right screen, held sideways. Tap Shift, Ctrl or Alt and it holds for the next key, or hold it as usual. Keys repeat.
- **Trackpad** on the whole left screen. Plasma sees a real touchpad: tap to click, two fingers to scroll or right-click, three to
  middle-click, pinch, three-finger swipe. Speed and the rest are in System Settings > Touchpad.
- **Pointer and new windows** are on the monitor, not under the keyboard.
- **Camera picture on the phone:** while GNOME's camera app (Snapshot) runs on the monitor, its picture is also on the keyboard's screen,
  beside the lens. Tap it to make it small. While it is there, a touch can still bring a new window to that screen.
- The phone icon on the keyboard closes both, and the screens are the phone's again.

**Built, but not tried with Plasma yet**
- The gamepad (the controller icon).
- The microphone key: tap, talk, tap, and the words are typed. It needs `arecord` and `whisper-cli` from
  [whisper.cpp](https://github.com/ggml-org/whisper.cpp) with a model; the package does not bring them.
- The camera picture during a video call in a browser.
- The phone as a computer's keyboard and touchpad, by USB. This worked with Windows 11 before the move to Plasma.

**Not there**
- It does not start by itself when a monitor is plugged in.
- Other phones: the names of the screens can be set, but nobody has tried one.

## What it needs

- KDE Plasma 6 on Wayland.
- A kernel with video over USB-C. OpenDuo's does not have it yet; our patches wait there as a [draft](https://github.com/Andy1210/OpenDuo/pull/34).
- For use on a computer: a kernel with USB HID gadget support.

## Install

On the phone:

    wget https://github.com/brysonwf/hingeboard/releases/download/v0.9.2/hingeboard_0.9.2_arm64.deb
    sudo apt install ./hingeboard_0.9.2_arm64.deb

Then restart the phone once: the package adds you to the group `input`, which may read the touchscreens.

With a monitor plugged in, in the Plasma session:

    systemctl --user start hingeboard-desk
    systemctl --user stop hingeboard-desk

**Update:** install the newer package the same way, then restart `hingeboard-desk`.

**Go back:** keep the old package and install it with `sudo apt install --allow-downgrades ./OLD.deb`. The last version for OpenDuo's own
interface is 0.8.1; it has no release: build it as below, after `git checkout 5f42204`.

**Remove:** `sudo apt remove hingeboard`

**Build it yourself,** on the phone; the package is then in `dist/`:

    sudo apt install git cargo libgtk-4-dev libgtk4-layer-shell-dev pkg-config
    git clone https://github.com/brysonwf/hingeboard
    cd hingeboard
    sh packaging/build-deb.sh

## On a computer, by USB

Not tried with Plasma yet, see above. `sudo systemctl start hingeboard-trackpad` with the computer on the cable makes both screens its
keyboard and touchpad; `stop` or unplugging ends it. Without a computer, the right screen alone becomes a trackpad for the phone.

**The computer can then also read and change the files in your home folder** (hidden ones are not shown). `sudo apt remove umtp-responder` turns that off.

## Settings

- `/etc/hingeboard.conf`: whose phone it is and which screen is which. The defaults are in [`session/hingeboard-user`](session/hingeboard-user).
- `~/.config/hingeboard/trackpad.conf`: only if you want Hingeboard's own gestures instead of Plasma's touchpad. Start with
  `device = mouse`; the rest is explained in [`src/gestures_cfg.rs`](src/gestures_cfg.rs).

## In this repository

| Folder | What |
|---|---|
| `src/` | the keyboard and the trackpad: Rust, GTK 4, kernel input devices |
| `session/`, `packaging/` | what starts them, and the package |
| `camera/`, `device/` | a camera app for this phone, still in the package; it goes once a standard one works there |
| `test/`, `tools/` | tests, most of them without a phone |

More: [development notes](RUST.md) and [version 0.1 for the first Surface Duo](docs/first-version.md), whose files are the ones at the top level.

## License

GPL-2.0-or-later, see [LICENSE](LICENSE). Written by Claude (Anthropic's AI), with Bryson directing and testing.
