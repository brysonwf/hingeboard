//! The kernel input devices Hingeboard types and points with (uinput): a keyboard, a mouse and an Xbox-360-style
//! gamepad (vendor 045e:028e, so games map it). Any compositor sees them as real devices, with no extra hop.
use evdev::uinput::{VirtualDevice, VirtualDeviceBuilder};
use evdev::{
    AbsInfo, AbsoluteAxisType, AttributeSet, BusType, EventType, InputEvent, InputId, Key, RelativeAxisType,
    UinputAbsSetup,
};
use std::io;

pub const PAD_BUTTONS: [Key; 8] = [
    Key::BTN_SOUTH,
    Key::BTN_EAST,
    Key::BTN_NORTH,
    Key::BTN_WEST,
    Key::BTN_TL,
    Key::BTN_TR,
    Key::BTN_SELECT,
    Key::BTN_START,
];

/// The longest pointer move sent as one event, in pixels (see Dev::motion).
const MOTION_STEP: i32 = 60;

pub struct Devices {
    kbd: VirtualDevice,
    mouse: VirtualDevice,
    pad: VirtualDevice,
}

fn keys(codes: impl IntoIterator<Item = Key>) -> AttributeSet<Key> {
    let mut set = AttributeSet::<Key>::new();
    for c in codes {
        set.insert(c);
    }
    set
}

fn keyboard(codes: impl IntoIterator<Item = Key>) -> io::Result<VirtualDevice> {
    VirtualDeviceBuilder::new()?.name("Hingeboard").with_keys(&keys(codes))?.build()
}

fn mouse() -> io::Result<VirtualDevice> {
    let mut rel = AttributeSet::<RelativeAxisType>::new();
    for a in
        [RelativeAxisType::REL_X, RelativeAxisType::REL_Y, RelativeAxisType::REL_WHEEL, RelativeAxisType::REL_HWHEEL]
    {
        rel.insert(a);
    }
    VirtualDeviceBuilder::new()?
        .name("Hingeboard trackpad")
        .with_keys(&keys([Key::BTN_LEFT, Key::BTN_RIGHT]))?
        .with_relative_axes(&rel)?
        .build()
}

fn gamepad() -> io::Result<VirtualDevice> {
    let stick = AbsInfo::new(0, -32768, 32767, 16, 128, 0);
    let mut b = VirtualDeviceBuilder::new()?
        .name("Hingeboard gamepad")
        .input_id(InputId::new(BusType::BUS_USB, 0x045e, 0x028e, 0x110))
        .with_keys(&keys(PAD_BUTTONS))?;
    for axis in [AbsoluteAxisType::ABS_X, AbsoluteAxisType::ABS_Y, AbsoluteAxisType::ABS_RX, AbsoluteAxisType::ABS_RY] {
        b = b.with_absolute_axis(&UinputAbsSetup::new(axis, stick))?;
    }
    b.build()
}

impl Devices {
    pub fn new(keyboard_codes: impl IntoIterator<Item = Key>) -> io::Result<Self> {
        Ok(Devices { kbd: keyboard(keyboard_codes)?, mouse: mouse()?, pad: gamepad()? })
    }

    pub fn key(&mut self, code: Key, down: bool) {
        let _ = self.kbd.emit(&[InputEvent::new(EventType::KEY, code.code(), down as i32)]);
    }

    /// One key press with the given modifiers held around it.
    pub fn tap(&mut self, mods: &[Key], code: Key) {
        mods.iter().for_each(|m| self.key(*m, true));
        self.key(code, true);
        self.key(code, false);
        mods.iter().rev().for_each(|m| self.key(*m, false));
    }

    pub fn button(&mut self, code: Key, down: bool) {
        let _ = self.mouse.emit(&[InputEvent::new(EventType::KEY, code.code(), down as i32)]);
    }

    /// Moves the pointer, in steps of at most MOTION_STEP: the compositor keeps a pointer that would leave every
    /// screen at the nearest screen edge, but one big jump (a fast swipe times acceleration) landed it on the phone
    /// panel that sits past a gap beside the monitor (Bryson 2026-12-20: "the mouse is on the wrong screen").
    pub fn motion(&mut self, dx: i32, dy: i32) {
        let steps = (dx.abs().max(dy.abs()) + MOTION_STEP - 1) / MOTION_STEP;
        let (mut sent_x, mut sent_y) = (0, 0);
        for i in 1..=steps {
            let (x, y) = (dx * i / steps - sent_x, dy * i / steps - sent_y);
            (sent_x, sent_y) = (sent_x + x, sent_y + y);
            let _ = self.mouse.emit(&[
                InputEvent::new(EventType::RELATIVE, RelativeAxisType::REL_X.0, x),
                InputEvent::new(EventType::RELATIVE, RelativeAxisType::REL_Y.0, y),
            ]);
        }
    }

    pub fn scroll(&mut self, dx: i32, dy: i32) {
        let _ = self.mouse.emit(&[
            InputEvent::new(EventType::RELATIVE, RelativeAxisType::REL_WHEEL.0, dy),
            InputEvent::new(EventType::RELATIVE, RelativeAxisType::REL_HWHEEL.0, dx),
        ]);
    }

    /// A thumbstick position, each axis -1.0..1.0 (side 0 = left stick ABS_X/Y, 1 = right stick ABS_RX/RY).
    pub fn stick(&mut self, side: u8, x: f64, y: f64) {
        let (ax, ay) = if side == 0 {
            (AbsoluteAxisType::ABS_X, AbsoluteAxisType::ABS_Y)
        } else {
            (AbsoluteAxisType::ABS_RX, AbsoluteAxisType::ABS_RY)
        };
        let v = |f: f64| (f.clamp(-1.0, 1.0) * 32767.0) as i32;
        let _ = self.pad.emit(&[
            InputEvent::new(EventType::ABSOLUTE, ax.0, v(x)),
            InputEvent::new(EventType::ABSOLUTE, ay.0, v(y)),
        ]);
    }

    pub fn pad_button(&mut self, code: Key, down: bool) {
        let _ = self.pad.emit(&[InputEvent::new(EventType::KEY, code.code(), down as i32)]);
    }
}
