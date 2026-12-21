//! The trackpad panel as a real laptop touchpad (Bryson 2026-12-20: "it needs to be perfectly like those nice OSX
//! laptop trackers"). The panel's touchscreen is grabbed and its fingers are passed straight to a virtual multitouch
//! touchpad (a clickpad), so libinput and the desktop do the pointer acceleration, tap-to-click, tap-and-drag,
//! two-finger scrolling and three/four-finger gestures exactly as on any Linux laptop, tunable in the desktop's
//! Touchpad settings. Hingeboard no longer moves the pointer itself in this mode.
use evdev::uinput::{VirtualDevice, VirtualDeviceBuilder};
use evdev::{
    AbsInfo, AbsoluteAxisType as A, AttributeSet, Device, EventType, InputEvent, InputEventKind as K, Key, PropType,
    UinputAbsSetup,
};

const SLOTS: usize = 10;
/// The Duo 2 panel (5.8", 1344 x 1892): 85.3 x 120.1 mm. Touchpad units: 100 per mm.
const PANEL_MM: (f64, f64) = (85.3, 120.1);
const PER_MM: i32 = 100;

/// Grabs the touchscreen `name` and feeds a virtual touchpad from it on its own thread. `rot` is the way the
/// trackpad is drawn (90 or 270: held sideways). Returns false if either device cannot be made.
pub fn start(name: &str, rot: i32) -> bool {
    let Some(mut dev) = evdev::enumerate().map(|(_, d)| d).find(|d| d.name() == Some(name)) else { return false };
    let Ok(abs) = dev.get_abs_state() else { return false };
    let span = |a: A| {
        let i = abs[a.0 as usize];
        (i.minimum as f64, (i.maximum - i.minimum).max(1) as f64)
    };
    let (sx, sy) = (span(A::ABS_MT_POSITION_X), span(A::ABS_MT_POSITION_Y));
    let sideways = rot == 90 || rot == 270;
    let (w_mm, h_mm) = if sideways { (PANEL_MM.1, PANEL_MM.0) } else { PANEL_MM };
    let (wmax, hmax) = ((w_mm * PER_MM as f64) as i32, (h_mm * PER_MM as f64) as i32);
    let pad = match build(wmax, hmax) {
        Ok(p) => p,
        Err(e) => {
            eprintln!("hingeboard: virtual touchpad: {e}");
            return false;
        }
    };
    if let Err(e) = dev.grab() {
        eprintln!("hingeboard: cannot grab {name}: {e}");
        return false;
    }
    std::thread::spawn(move || forward(dev, pad, sx, sy, rot, (wmax, hmax)));
    true
}

fn axis(a: A, max: i32, res: i32) -> UinputAbsSetup {
    UinputAbsSetup::new(a, AbsInfo::new(0, 0, max, 0, 0, res))
}

fn build(wmax: i32, hmax: i32) -> std::io::Result<VirtualDevice> {
    let keys = AttributeSet::from_iter([
        Key::BTN_LEFT,
        Key::BTN_TOUCH,
        Key::BTN_TOOL_FINGER,
        Key::BTN_TOOL_DOUBLETAP,
        Key::BTN_TOOL_TRIPLETAP,
        Key::BTN_TOOL_QUADTAP,
        Key::BTN_TOOL_QUINTTAP,
    ]);
    let props = AttributeSet::from_iter([PropType::POINTER, PropType::BUTTONPAD]);
    VirtualDeviceBuilder::new()?
        .name("Hingeboard touchpad")
        .with_keys(&keys)?
        .with_properties(&props)?
        .with_absolute_axis(&axis(A::ABS_X, wmax, PER_MM))?
        .with_absolute_axis(&axis(A::ABS_Y, hmax, PER_MM))?
        .with_absolute_axis(&axis(A::ABS_MT_SLOT, SLOTS as i32 - 1, 0))?
        .with_absolute_axis(&axis(A::ABS_MT_TRACKING_ID, 65535, 0))?
        .with_absolute_axis(&axis(A::ABS_MT_POSITION_X, wmax, PER_MM))?
        .with_absolute_axis(&axis(A::ABS_MT_POSITION_Y, hmax, PER_MM))?
        .build()
}

/// Panel position (0..1, native) -> touchpad units, turned the way the trackpad is held (as app::unrotate).
fn place(rot: i32, x: f64, y: f64, (wmax, hmax): (i32, i32)) -> (i32, i32) {
    let (u, v) = match rot {
        90 => (y, 1.0 - x),
        270 => (1.0 - y, x),
        _ => (x, y),
    };
    ((u * wmax as f64) as i32, (v * hmax as f64) as i32)
}

fn ev(kind: EventType, code: u16, value: i32) -> InputEvent {
    InputEvent::new(kind, code, value)
}

fn forward(mut dev: Device, mut pad: VirtualDevice, sx: (f64, f64), sy: (f64, f64), rot: i32, size: (i32, i32)) {
    let mut pos = [(0.0f64, 0.0f64); SLOTS];
    let (mut down, mut was, mut moved) = ([false; SLOTS], [false; SLOTS], [false; SLOTS]);
    let (mut slot, mut next_id) = (0usize, 1i32);
    let mut ids = [-1i32; SLOTS];
    loop {
        let Ok(events) = dev.fetch_events() else { return };
        for e in events {
            let v = e.value();
            match e.kind() {
                K::AbsAxis(A::ABS_MT_SLOT) => slot = (v.max(0) as usize).min(SLOTS - 1),
                K::AbsAxis(A::ABS_MT_TRACKING_ID) => down[slot] = v >= 0,
                K::AbsAxis(A::ABS_MT_POSITION_X) => (pos[slot].0, moved[slot]) = ((v as f64 - sx.0) / sx.1, true),
                K::AbsAxis(A::ABS_MT_POSITION_Y) => (pos[slot].1, moved[slot]) = ((v as f64 - sy.0) / sy.1, true),
                K::Synchronization(_) => {
                    let mut out = Vec::with_capacity(32);
                    for i in 0..SLOTS {
                        if !(down[i] || was[i]) || (was[i] == down[i] && !moved[i]) {
                            continue;
                        }
                        out.push(ev(EventType::ABSOLUTE, A::ABS_MT_SLOT.0, i as i32));
                        if down[i] && !was[i] {
                            ids[i] = next_id;
                            next_id = (next_id % 65535) + 1;
                            out.push(ev(EventType::ABSOLUTE, A::ABS_MT_TRACKING_ID.0, ids[i]));
                        }
                        if down[i] {
                            let (x, y) = place(rot, pos[i].0, pos[i].1, size);
                            out.push(ev(EventType::ABSOLUTE, A::ABS_MT_POSITION_X.0, x));
                            out.push(ev(EventType::ABSOLUTE, A::ABS_MT_POSITION_Y.0, y));
                        } else {
                            out.push(ev(EventType::ABSOLUTE, A::ABS_MT_TRACKING_ID.0, -1));
                        }
                    }
                    let fingers = down.iter().filter(|d| **d).count();
                    let changed = !out.is_empty() || down != was;
                    if changed {
                        tool_state(&mut out, fingers, &down, &pos, rot, size);
                        if pad.emit(&out).is_err() {
                            return;
                        }
                    }
                    was = down;
                    moved = [false; SLOTS];
                }
                _ => {}
            }
        }
    }
}

/// BTN_TOUCH, the one BTN_TOOL_* for the finger count, and the single-touch position of the first finger.
fn tool_state(
    out: &mut Vec<InputEvent>,
    fingers: usize,
    down: &[bool; SLOTS],
    pos: &[(f64, f64); SLOTS],
    rot: i32,
    size: (i32, i32),
) {
    let tools = [
        Key::BTN_TOOL_FINGER,
        Key::BTN_TOOL_DOUBLETAP,
        Key::BTN_TOOL_TRIPLETAP,
        Key::BTN_TOOL_QUADTAP,
        Key::BTN_TOOL_QUINTTAP,
    ];
    out.push(ev(EventType::KEY, Key::BTN_TOUCH.code(), (fingers > 0) as i32));
    for (n, k) in tools.iter().enumerate() {
        out.push(ev(EventType::KEY, k.code(), (fingers == n + 1 || (n == 4 && fingers > 5)) as i32));
    }
    if let Some(i) = (0..SLOTS).find(|i| down[*i]) {
        let (x, y) = place(rot, pos[i].0, pos[i].1, size);
        out.push(ev(EventType::ABSOLUTE, A::ABS_X.0, x));
        out.push(ev(EventType::ABSOLUTE, A::ABS_Y.0, y));
    }
}
