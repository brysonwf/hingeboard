//! The kernel input devices Hingeboard types and points with (uinput): a keyboard, a mouse and an Xbox-360-style
//! gamepad (vendor 045e:028e, so games map it). Any compositor sees them as real devices, with no extra hop.
use crate::usbhid::Usb;
use evdev::uinput::{VirtualDevice, VirtualDeviceBuilder};
use evdev::{
    AbsInfo, AbsoluteAxisType, AttributeSet, BusType, EventType, InputEvent, InputId, Key, RelativeAxisType,
    UinputAbsSetup,
};
use std::io;
use std::sync::{Arc, Mutex};

/// All of an Xbox 360 controller's buttons, also the three the panel does not show: games find a button by its place
/// in this list.
pub const PAD_BUTTONS: [Key; 11] = [
    Key::BTN_SOUTH,
    Key::BTN_EAST,
    Key::BTN_NORTH,
    Key::BTN_WEST,
    Key::BTN_TL,
    Key::BTN_TR,
    Key::BTN_SELECT,
    Key::BTN_START,
    Key::BTN_MODE,
    Key::BTN_THUMBL,
    Key::BTN_THUMBR,
];

/// The longest pointer move sent as one event, in pixels (see Dev::motion).
const MOTION_STEP: i32 = 60;

/// One device, shared by the window and the trackpad's thread.
#[derive(Clone)]
struct Shared(Arc<Mutex<Sink>>);

/// Where the events go: a device of this phone, or the computer it is plugged into.
enum Sink {
    Here(VirtualDevice),
    Computer(Usb),
}

impl Shared {
    fn new(s: Sink) -> Self {
        Shared(Arc::new(Mutex::new(s)))
    }
    fn emit(&self, ev: &[InputEvent]) -> io::Result<()> {
        match &mut *self.0.lock().unwrap_or_else(|p| p.into_inner()) {
            Sink::Here(d) => d.emit(ev),
            Sink::Computer(u) => u.emit(ev),
        }
    }
}

#[derive(Clone)]
pub struct Devices {
    kbd: Shared,
    mouse: Shared,
    /// None on the trackpad's panel, which has no buttons: a game would take that one and hear nothing.
    pad: Option<Shared>,
    /// High-resolution scroll sent but not yet a whole notch (horizontal, vertical; 120 = a notch).
    notch: (i32, i32),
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
    for a in [
        RelativeAxisType::REL_X,
        RelativeAxisType::REL_Y,
        RelativeAxisType::REL_WHEEL,
        RelativeAxisType::REL_HWHEEL,
        RelativeAxisType::REL_WHEEL_HI_RES,
        RelativeAxisType::REL_HWHEEL_HI_RES,
    ] {
        rel.insert(a);
    }
    VirtualDeviceBuilder::new()?
        .name("Hingeboard trackpad")
        .with_keys(&keys([Key::BTN_LEFT, Key::BTN_RIGHT, Key::BTN_MIDDLE]))?
        .with_relative_axes(&rel)?
        .build()
}

/// Every axis of the real controller, in its order, also the triggers and the hat that nothing here moves: games find the
/// right stick by its number, and without the triggers it was taken for one.
fn pad_axes() -> [(AbsoluteAxisType, AbsInfo); 8] {
    let stick = AbsInfo::new(0, -32768, 32767, 16, 128, 0);
    let trigger = AbsInfo::new(0, 0, 255, 0, 0, 0);
    let hat = AbsInfo::new(0, -1, 1, 0, 0, 0);
    [
        (AbsoluteAxisType::ABS_X, stick),
        (AbsoluteAxisType::ABS_Y, stick),
        (AbsoluteAxisType::ABS_Z, trigger),
        (AbsoluteAxisType::ABS_RX, stick),
        (AbsoluteAxisType::ABS_RY, stick),
        (AbsoluteAxisType::ABS_RZ, trigger),
        (AbsoluteAxisType::ABS_HAT0X, hat),
        (AbsoluteAxisType::ABS_HAT0Y, hat),
    ]
}

fn gamepad() -> io::Result<VirtualDevice> {
    let mut b = VirtualDeviceBuilder::new()?
        .name("Hingeboard gamepad")
        .input_id(InputId::new(BusType::BUS_USB, 0x045e, 0x028e, 0x110))
        .with_keys(&keys(PAD_BUTTONS))?;
    for (axis, info) in pad_axes() {
        b = b.with_absolute_axis(&UinputAbsSetup::new(axis, info))?;
    }
    b.build()
}

impl Devices {
    pub fn new(keyboard_codes: impl IntoIterator<Item = Key>) -> io::Result<Self> {
        let (kbd, mouse) = match crate::usbhid::dir() {
            Some(d) => (Sink::Computer(Usb::keyboard(&d)?), Sink::Computer(Usb::mouse(&d)?)),
            None => (Sink::Here(keyboard(keyboard_codes)?), Sink::Here(mouse()?)),
        };
        Ok(Devices {
            kbd: Shared::new(kbd),
            mouse: Shared::new(mouse),
            pad: if crate::scene::trackpad_role() { None } else { Some(Shared::new(Sink::Here(gamepad()?))) },
            notch: (0, 0),
        })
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

    /// Smooth scrolling in high-resolution units (120 = one notch; + = up / right): the hi-res axes for apps that
    /// read them, and a whole notch on the classic wheel each time 120 add up (the kernel's own rule for both).
    pub fn scroll_smooth(&mut self, h: i32, v: i32) {
        if h == 0 && v == 0 {
            return;
        }
        self.notch = (self.notch.0 + h, self.notch.1 + v);
        let (nh, nv) = (self.notch.0 / 120, self.notch.1 / 120);
        self.notch = (self.notch.0 - nh * 120, self.notch.1 - nv * 120);
        let mut ev = vec![
            InputEvent::new(EventType::RELATIVE, RelativeAxisType::REL_WHEEL_HI_RES.0, v),
            InputEvent::new(EventType::RELATIVE, RelativeAxisType::REL_HWHEEL_HI_RES.0, h),
        ];
        if nv != 0 {
            ev.push(InputEvent::new(EventType::RELATIVE, RelativeAxisType::REL_WHEEL.0, nv));
        }
        if nh != 0 {
            ev.push(InputEvent::new(EventType::RELATIVE, RelativeAxisType::REL_HWHEEL.0, nh));
        }
        let _ = self.mouse.emit(&ev);
    }

    /// Zoom steps as Ctrl + wheel (+ = in), what browsers, viewers and editors zoom with.
    pub fn zoom(&mut self, steps: i32) {
        self.key(Key::KEY_LEFTCTRL, true);
        let _ = self.mouse.emit(&[InputEvent::new(EventType::RELATIVE, RelativeAxisType::REL_WHEEL.0, steps)]);
        self.key(Key::KEY_LEFTCTRL, false);
    }

    /// A thumbstick position, each axis -1.0..1.0 (side 0 = left stick ABS_X/Y, 1 = right stick ABS_RX/RY).
    pub fn stick(&mut self, side: u8, x: f64, y: f64) {
        let (ax, ay) = if side == 0 {
            (AbsoluteAxisType::ABS_X, AbsoluteAxisType::ABS_Y)
        } else {
            (AbsoluteAxisType::ABS_RX, AbsoluteAxisType::ABS_RY)
        };
        let v = |f: f64| (f.clamp(-1.0, 1.0) * 32767.0) as i32;
        self.pad_emit(&[
            InputEvent::new(EventType::ABSOLUTE, ax.0, v(x)),
            InputEvent::new(EventType::ABSOLUTE, ay.0, v(y)),
        ]);
    }

    pub fn pad_button(&mut self, code: Key, down: bool) {
        self.pad_emit(&[InputEvent::new(EventType::KEY, code.code(), down as i32)]);
    }

    fn pad_emit(&self, ev: &[InputEvent]) {
        if let Some(p) = &self.pad {
            let _ = p.emit(ev);
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    /// The numbers in SDL's map for 045e:028e: x:b2 y:b3 back:b6 start:b7, leftx:a0 lefty:a1 rightx:a3 righty:a4.
    #[test]
    fn games_find_every_control_of_an_xbox_pad() {
        let mut buttons = PAD_BUTTONS.map(|k| k.code());
        buttons.sort();
        let button = |k: Key| buttons.iter().position(|c| *c == k.code());
        assert_eq!(button(Key::BTN_NORTH), Some(2)); // the kernel's name for X on this controller
        assert_eq!(button(Key::BTN_WEST), Some(3)); // and for Y
        assert_eq!((button(Key::BTN_SELECT), button(Key::BTN_START)), (Some(6), Some(7)));
        let axes = pad_axes().map(|(a, _)| a.0);
        assert!(axes.windows(2).all(|w| w[0] < w[1]));
        assert_eq!((axes[3], axes[4]), (AbsoluteAxisType::ABS_RX.0, AbsoluteAxisType::ABS_RY.0));
    }
}
