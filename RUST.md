# Hingeboard (Rust): development notes

What it does and how to install it: [README.md](README.md). These notes are what was learned on the way, with dates.

**Still to do**
- The trackpad should feel exactly like a Mac's (Bryson's goal). Bryson uses one every day and says what feels off; one
  change at a time. With a monitor the feel is the compositor's (Plasma's System Settings > Touchpad), not `src/gestures.rs`.
- Not yet seen on the phone with Plasma: which touchscreen belongs to which panel, a panel turned by KWin while Hingeboard runs,
  windows left on the panels, and the screens staying lit while the phone is a computer's keyboard.

**Design = Hingeboard 0.1's** (Bryson 2026-12-17: "I preferred my layout", "move the hinge board design back to the way
it used to be with the icons"): true-black outline keys, the hinge dead strip with the icon row (mouse L / R, mic,
keys<->pad, exit), the fingertip gamepad with the middle column; the trackpad is the OTHER screen (not on the keyboard
panel). The mic: tap, talk, tap - whisper.cpp on the phone types the words (src/dictate.rs). Hingeboard is a keyboard
and a trackpad, not a desktop: the desktop is Plasma's (from 0.9). The desktops before it
(labwc + LXQt with swap, flip and TV only; MATE until 0.5.1; the additions to OpenDuo's until 0.8.1) are in the history.

Built natively on the Surface Duo 2 (OpenDuo, Debian 13, rustc 1.85: `cargo build --release`, ~2 min) and in WSL
(`--render OUT.png [--pad]` draws the panel without a screen). Install: the binary to /usr/local/bin, the udev rule
`70-hingeboard-uinput.rules` (uinput for the "input" group; add the user to it), a .desktop entry.

- **2026-12-21: the trackpad is Hingeboard's own** (Bryson: "100% owned by hingeboard", "independent", "phone only"): the
  panel's touchscreen is grabbed and `src/gestures.rs` (pure, unit-tested) turns fingers into pointer moves (speed gain),
  tap = left click, tap + touch-and-move = drag, two-finger scroll the content's way with a glide, pinch = zoom
  (Ctrl + wheel), two- / three-finger tap = right / middle click; `src/trackpad.rs` sends them through Hingeboard's own
  mouse (high-resolution wheels). No compositor touchpad settings: the same on every phone OS. The libinput virtual
  touchpad (vtouchpad.rs) and the KWin settings of branch trackpad-mac are superseded. `tools/gesture-e2e.py` tests it
  without hands (a fake touchscreen in, the mouse read back): all 5 gestures pass on a Duo 2.
- **A real touchpad (12-21, "hardware as a trackpad and not emulated")**: `src/vtouchpad.rs` puts the panel's fingers
  unchanged into a multitouch touchpad device ("Hingeboard touchpad", ID_INPUT_TOUCHPAD, the panel's true size), so the
  system does what it does for a laptop's: glide, smooth pinch, three-finger swipes. `device = touchpad` in
  trackpad.conf or HINGEBOARD_PAD_DEVICE=touchpad; it needs a compositor that sets touchpads up (GNOME, Plasma, and
  duo-wc with OpenDuo branch duo-wc-touchpad). Without it the gestures below run, through a virtual mouse.
- **Mac feel (12-21, "exactly like the mac")**: a smooth acceleration curve (fine when slow, far when fast; finger speed
  smoothed), a resting thumb ignored, scrolling 1:1 when slow and faster on flicks with a Mac-like glide (speeds per
  touchscreen frame: the second finger of a frame came 0 ms after the first and made a flick glide 80 notches), and
  three-finger drag. ~/.config/hingeboard/trackpad.conf: `speed = 1.0` (0.3-3), `natural = on`, `three_finger_drag =
  off`. Not possible from a virtual mouse: smooth pinch and three-finger swipes (those need the compositor's pointer
  gestures); pinch zooms in Ctrl + wheel steps.
- **Hardware trackpad (12-21, "stop giving the os the screen and hardware convert it to a trackpad")**:
  `hingeboard --hardware-trackpad --touch NAME` takes the touchscreen from the kernel, draws nothing and needs no compositor
  or layer shell (so it runs on OpenDuo). With the keyboard it is one program: HINGEBOARD_PAD_TOUCH=NAME makes the
  other panel the trackpad. Closing Hingeboard gives the touchscreen back (Bryson: "No 5 finger restore", "Hingeboard
  closing will resolve").
- On the phone's own screen (no monitor) the pointer goes at `phone_speed = 0.5`: at monitor speed one swipe crossed the
  450-point panel nearly twice (real touchscreen, touches played in, 12-21).
- **The system accelerated the pointer a second time** (12-21): compositors run every mouse through libinput, whose default
  profile doubled fast moves (247 sent, 484 arrived), so the Mac curve was bent on every OS. Hingeboard divides that known
  factor out (`system_accel = off` where the desktop's mouse acceleration is flat).
- Speeds use the kernel's frame times on a thread of their own; taps hold the button 0.18 s so a tap-drag is one press
  (`tap_drag = off` in trackpad.conf: instant clicks, no tap-drag).
- Works on the Duo: the three input devices (Hingeboard, Hingeboard trackpad, Hingeboard gamepad), the layer surface on
  DSI-1, rotated for laptop posture (`--rotate 90`), over the whole panel (exclusive zone -1).
- **KWin gives the layer shell to every program** (6.3.6, `src/wayland_server.cpp`: its list of restricted interfaces does not
  hold it), so no trusted start as with OpenDuo's compositor. The keys, the trackpad and the gamepad are uinput devices, and
  the touchscreen is read from the kernel: the `input` group is enough, KWin is not asked.
- **What KWin needs to be told** is in `session/hingeboard-kwin`: the panels apart from the monitor, which touchscreen is which
  panel's, and once how the touchpad taps and scrolls.
- Gtk4-layer-shell must load before libwayland-client: main() re-runs itself with LD_PRELOAD (HINGEBOARD_PRELOADED).
- Redraw confirmed on the Duo (panel woken with `duoctl set_power DSI-1 on`): splash fades, keyboard + trackpad drawn.
- Thumbsticks (2026-12-17): touch the gamepad off its buttons and a stick appears under the thumb (left half = left stick
  ABS_X/Y, right half = right stick ABS_RX/RY), recentred on lift.
