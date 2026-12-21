//! The panel as a real touchpad (Bryson 2026-12-21: "hardware as a trackpad and not emulated"): the grabbed
//! touchscreen's fingers go unchanged into a multitouch touchpad device, as a laptop's touchpad sends them. The system
//! (libinput and the compositor) does the rest: pointer speed, taps, scrolling with the apps' own glide, smooth pinch,
//! three-finger swipes. `device = touchpad` in trackpad.conf or HINGEBOARD_PAD_DEVICE=touchpad; it needs a compositor
//! that sets touchpads up (tap to click, gestures). Otherwise gestures.rs does it all through a virtual mouse.
use crate::padtouch::{Finger, Frame};
use evdev::uinput::{VirtualDevice, VirtualDeviceBuilder};
use evdev::{AbsInfo, AbsoluteAxisType as A, AttributeSet, EventType, InputEvent, Key, PropType, UinputAbsSetup};
use std::sync::mpsc::Receiver;

const SLOTS: usize = 10;
/// Touchpad units per millimetre.
const PER_MM: f64 = 100.0;
/// The touchpad says it is this much larger than the glass (mm: left and right, top, bottom). libinput ignores fingers
/// near a touchpad's edges (palms at the sides and the top, thumbs and buttons at the bottom); this puts those strips
/// outside the glass, so the trackpad owns the whole screen (Bryson 2026-12-21; measured: 8 mm at each side were dead).
const MARGIN: (f64, f64, f64) = (10.0, 10.0, 20.0);
const TOOLS: [Key; 5] = [
    Key::BTN_TOOL_FINGER,
    Key::BTN_TOOL_DOUBLETAP,
    Key::BTN_TOOL_TRIPLETAP,
    Key::BTN_TOOL_QUADTAP,
    Key::BTN_TOOL_QUINTTAP,
];

/// A touchpad of `mm` (as it is held: width, height).
pub fn build(mm: (f64, f64)) -> std::io::Result<VirtualDevice> {
    let mut keys = AttributeSet::from_iter(TOOLS);
    keys.insert(Key::BTN_LEFT);
    keys.insert(Key::BTN_TOUCH);
    let props = AttributeSet::from_iter([PropType::POINTER, PropType::BUTTONPAD]);
    let axis = |a, max: i32, res| UinputAbsSetup::new(a, AbsInfo::new(0, 0, max, 0, 0, res));
    let (w, h) = (mm.0 + 2.0 * MARGIN.0, mm.1 + MARGIN.1 + MARGIN.2);
    let (w, h, res) = ((w * PER_MM) as i32, (h * PER_MM) as i32, PER_MM as i32);
    VirtualDeviceBuilder::new()?
        .name("Hingeboard touchpad")
        .with_keys(&keys)?
        .with_properties(&props)?
        .with_absolute_axis(&axis(A::ABS_X, w, res))?
        .with_absolute_axis(&axis(A::ABS_Y, h, res))?
        .with_absolute_axis(&axis(A::ABS_MT_SLOT, SLOTS as i32 - 1, 0))?
        .with_absolute_axis(&axis(A::ABS_MT_TRACKING_ID, 65535, 0))?
        .with_absolute_axis(&axis(A::ABS_MT_POSITION_X, w, res))?
        .with_absolute_axis(&axis(A::ABS_MT_POSITION_Y, h, res))?
        .build()
}

/// The fingers as a touchpad reports them, one frame at a time.
#[derive(Default)]
pub struct Pad {
    down: [Option<(f64, f64)>; SLOTS],
    last_id: i32,
}

impl Pad {
    /// One touchscreen frame; `place` turns a panel position (0..1) into millimetres on the touchpad.
    pub fn frame(&mut self, fingers: &[Finger], place: impl Fn(f64, f64) -> (f64, f64)) -> Vec<InputEvent> {
        let mut out = Vec::with_capacity(32);
        let mut abs = |a: A, v: i32| out.push(InputEvent::new(EventType::ABSOLUTE, a.0, v));
        for f in fingers {
            let (Finger::Down(i, ..) | Finger::Move(i, ..) | Finger::Up(i)) = *f;
            if i >= SLOTS {
                continue;
            }
            abs(A::ABS_MT_SLOT, i as i32);
            match *f {
                Finger::Up(_) => {
                    self.down[i] = None;
                    abs(A::ABS_MT_TRACKING_ID, -1);
                }
                Finger::Down(_, x, y) | Finger::Move(_, x, y) => {
                    if self.down[i].is_none() {
                        self.last_id = self.last_id % 65535 + 1;
                        abs(A::ABS_MT_TRACKING_ID, self.last_id);
                    }
                    let (x, y) = place(x, y);
                    let (x, y) = (x + MARGIN.0, y + MARGIN.1);
                    self.down[i] = Some((x, y));
                    abs(A::ABS_MT_POSITION_X, (x * PER_MM) as i32);
                    abs(A::ABS_MT_POSITION_Y, (y * PER_MM) as i32);
                }
            }
        }
        if let Some((x, y)) = self.down.iter().flatten().next() {
            abs(A::ABS_X, (x * PER_MM) as i32);
            abs(A::ABS_Y, (y * PER_MM) as i32);
        }
        let n = self.down.iter().flatten().count();
        let mut key = |k: Key, on: bool| out.push(InputEvent::new(EventType::KEY, k.code(), on as i32));
        key(Key::BTN_TOUCH, n > 0);
        TOOLS.iter().enumerate().for_each(|(i, k)| key(*k, n.min(TOOLS.len()) == i + 1));
        out
    }
}

/// Feeds the touchpad until the touchscreen goes away.
pub fn run(mut dev: VirtualDevice, rx: Receiver<Frame>, place: impl Fn(f64, f64) -> (f64, f64)) {
    let mut pad = Pad::default();
    let mut next = None;
    while let Some(mut f) = next.take().or_else(|| rx.recv().ok()) {
        // Frames that piled up go out as one: sent in the same instant they look like a finger that jumps, which
        // libinput throws away.
        while let Ok(later) = rx.try_recv() {
            if !later.fingers.iter().chain(&f.fingers).all(|c| matches!(c, Finger::Move(..))) {
                next = Some(later);
                break;
            }
            f.fingers.extend(later.fingers);
        }
        if let Err(e) = dev.emit(&pad.frame(&f.fingers, &place)) {
            eprintln!("hingeboard: the touchpad stopped: {e}");
            return;
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    fn val(ev: &[InputEvent], kind: EventType, code: u16) -> Vec<i32> {
        ev.iter().filter(|e| e.event_type() == kind && e.code() == code).map(|e| e.value()).collect()
    }

    #[test]
    fn fingers_arrive_as_they_are() {
        let (mut p, mm) = (Pad::default(), |x: f64, y: f64| (x * 100.0, y * 80.0));
        let e = p.frame(&[Finger::Down(0, 0.5, 0.5), Finger::Down(1, 0.6, 0.5)], mm);
        assert_eq!(val(&e, EventType::ABSOLUTE, A::ABS_MT_TRACKING_ID.0), [1, 2]);
        assert_eq!(val(&e, EventType::ABSOLUTE, A::ABS_MT_POSITION_X.0), [6000, 7000]);
        assert_eq!(val(&e, EventType::KEY, Key::BTN_TOOL_DOUBLETAP.code()), [1]);
        assert_eq!(val(&e, EventType::KEY, Key::BTN_TOOL_FINGER.code()), [0]);
        let e = p.frame(&[Finger::Move(1, 0.7, 0.5)], mm);
        assert!(val(&e, EventType::ABSOLUTE, A::ABS_MT_TRACKING_ID.0).is_empty(), "the same finger");
        let e = p.frame(&[Finger::Up(0), Finger::Up(1)], mm);
        assert_eq!(val(&e, EventType::ABSOLUTE, A::ABS_MT_TRACKING_ID.0), [-1, -1]);
        assert_eq!(val(&e, EventType::KEY, Key::BTN_TOUCH.code()), [0]);
        assert_eq!(val(&e, EventType::KEY, Key::BTN_TOOL_DOUBLETAP.code()), [0]);
    }
}
