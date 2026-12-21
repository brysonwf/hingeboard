//! The trackpad panel's touchscreen, read straight from the kernel and grabbed (monitor mode only). Through the
//! compositor every touch moved the pointer onto the panel and hid it (labwc warps the cursor to a touch), so the
//! pointer never stayed on the monitor; grabbed, only Hingeboard sees these fingers.
use crate::app::State;
use evdev::{AbsoluteAxisType as A, Device, InputEventKind as K};
use gtk::glib;
use gtk::prelude::*;
use std::cell::RefCell;
use std::rc::Rc;
use std::sync::mpsc::{channel, Receiver, Sender};
use std::time::SystemTime;

/// One finger change, positions as 0..1 of the panel (native orientation, like an output with transform normal).
pub enum Finger {
    Down(usize, f64, f64),
    Move(usize, f64, f64),
    Up(usize),
}

/// Everything the fingers did in one touchscreen frame, and when (the kernel's own time of it).
pub struct Frame {
    pub at: SystemTime,
    pub fingers: Vec<Finger>,
}

const SLOTS: usize = 10;

/// A panel size for touchscreens that do not report their resolution: HINGEBOARD_PANEL_MM="w,h", else a 5.8" panel.
const PANEL_MM: (f64, f64) = (85.3, 120.1);

/// Opens the touchscreen named `name`, grabs it and reads it on its own thread. Also returns the panel's size in
/// millimetres (native orientation): from the touchscreen's resolution when it reports one.
pub fn open(name: &str) -> Option<(Receiver<Frame>, (f64, f64))> {
    let mut dev = evdev::enumerate().map(|(_, d)| d).find(|d| d.name() == Some(name))?;
    let abs = dev.get_abs_state().ok()?;
    let span = |a: A| {
        let i = abs[a.0 as usize];
        (i.minimum as f64, (i.maximum - i.minimum).max(1) as f64)
    };
    let (sx, sy) = (span(A::ABS_MT_POSITION_X), span(A::ABS_MT_POSITION_Y));
    let res = |a: A| abs[a.0 as usize].resolution as f64;
    let (rx_, ry_) = (res(A::ABS_MT_POSITION_X), res(A::ABS_MT_POSITION_Y));
    let mm = if rx_ > 0.0 && ry_ > 0.0 { (sx.1 / rx_, sy.1 / ry_) } else { panel_mm() };
    if let Err(e) = dev.grab() {
        eprintln!("hingeboard: cannot grab {name}: {e}");
        return None;
    }
    let (tx, rx) = channel();
    std::thread::spawn(move || read(dev, sx, sy, tx));
    Some((rx, mm))
}

fn panel_mm() -> (f64, f64) {
    let env = std::env::var("HINGEBOARD_PANEL_MM").unwrap_or_default();
    let mut it = env.split(',').filter_map(|v| v.trim().parse::<f64>().ok());
    match (it.next(), it.next()) {
        (Some(w), Some(h)) if w > 0.0 && h > 0.0 => (w, h),
        _ => PANEL_MM,
    }
}

/// Multitouch protocol B: slots, a tracking id per finger (-1 = lifted), positions; sent at each SYN_REPORT.
fn read(mut dev: Device, sx: (f64, f64), sy: (f64, f64), tx: Sender<Frame>) {
    let (mut pos, mut down, mut was, mut moved) =
        ([(0.0f64, 0.0f64); SLOTS], [false; SLOTS], [false; SLOTS], [false; SLOTS]);
    let (mut slot, mut ids) = (0usize, [-1i32; SLOTS]);
    let mut replaced = [false; SLOTS]; // a new finger took the slot within one frame
    loop {
        let Ok(events) = dev.fetch_events() else { return };
        for ev in events {
            let v = ev.value();
            match ev.kind() {
                K::AbsAxis(A::ABS_MT_SLOT) => slot = (v.max(0) as usize).min(SLOTS - 1),
                K::AbsAxis(A::ABS_MT_TRACKING_ID) => {
                    replaced[slot] |= was[slot] && v >= 0 && v != ids[slot];
                    (ids[slot], down[slot]) = (v, v >= 0);
                }
                K::AbsAxis(A::ABS_MT_POSITION_X) => (pos[slot].0, moved[slot]) = ((v as f64 - sx.0) / sx.1, true),
                K::AbsAxis(A::ABS_MT_POSITION_Y) => (pos[slot].1, moved[slot]) = ((v as f64 - sy.0) / sy.1, true),
                K::Synchronization(_) => {
                    let mut fingers = Vec::new();
                    for i in 0..SLOTS {
                        if std::mem::take(&mut replaced[i]) && down[i] {
                            fingers.push(Finger::Up(i));
                            was[i] = false;
                        }
                        let f = match (was[i], down[i]) {
                            (false, true) => Some(Finger::Down(i, pos[i].0, pos[i].1)),
                            (true, true) if moved[i] => Some(Finger::Move(i, pos[i].0, pos[i].1)),
                            (true, false) => Some(Finger::Up(i)),
                            _ => None,
                        };
                        fingers.extend(f);
                        (was[i], moved[i]) = (down[i], false);
                    }
                    if !fingers.is_empty() && tx.send(Frame { at: ev.timestamp(), fingers }).is_err() {
                        return;
                    }
                }
                _ => {}
            }
        }
    }
}

/// Feeds the grabbed fingers into the window's touch handling (begin/update/end, ids apart from GTK's) every 8 ms.
/// Falls back to GTK's touches if the grab fails.
pub fn attach(st: &Rc<RefCell<State>>, area: &gtk::DrawingArea, win: &gtk::ApplicationWindow) {
    let Ok(name) = std::env::var("HINGEBOARD_TOUCH") else { return };
    let Some((rx, _)) = open(&name) else { return };
    let (st, area, win) = (st.clone(), area.clone(), win.clone());
    glib::timeout_add_local(std::time::Duration::from_millis(8), move || {
        let mut dirty = false;
        let (aw, ah) = (area.width() as f64, area.height() as f64);
        let rot = st.borrow().rotate;
        let at = |x: f64, y: f64| crate::app::unrotate(rot, aw, ah, x * aw, y * ah);
        for f in std::iter::from_fn(|| rx.try_recv().ok()).flat_map(|fr| fr.fingers) {
            dirty = true;
            match f {
                Finger::Down(i, x, y) => {
                    let (x, y) = at(x, y);
                    crate::app::begin(&st, &area, &win, ID + i, x, y)
                }
                Finger::Move(i, x, y) => {
                    let (x, y) = at(x, y);
                    crate::app::update(&st, ID + i, x, y)
                }
                Finger::Up(i) => crate::app::end(&st, ID + i),
            }
        }
        if dirty {
            area.queue_draw();
        }
        glib::ControlFlow::Continue
    });
}

/// Finger ids for grabbed touches (GTK's are pointers, far from these).
const ID: usize = 1;
