//! The trackpad panel's touchscreen, read straight from the kernel and grabbed (monitor mode only). Through the
//! compositor every touch moved the pointer onto the panel and hid it (labwc warps the cursor to a touch), so the
//! pointer never stayed on the monitor; grabbed, only Hingeboard sees these fingers.
use crate::app::State;
use evdev::{AbsoluteAxisType as A, Device, InputEvent, InputEventKind as K};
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

pub const SLOTS: usize = 10;

/// A panel size for touchscreens that do not report their resolution: HINGEBOARD_PANEL_MM="w,h", else a 5.8" panel.
const PANEL_MM: (f64, f64) = (85.3, 120.1);

/// Lowest value and span of an axis.
type Span = (f64, f64);

/// The touchscreen named `name`, what reads its fingers, and the panel's size in millimetres (native orientation): from the
/// touchscreen's resolution when it reports one.
pub fn find(name: &str) -> Option<(Device, Decoder, (f64, f64))> {
    let dev = evdev::enumerate().map(|(_, d)| d).find(|d| d.name() == Some(name))?;
    let abs = dev.get_abs_state().ok()?;
    let span = |a: A| {
        let i = abs[a.0 as usize];
        (i.minimum as f64, (i.maximum - i.minimum).max(1) as f64)
    };
    let (sx, sy) = (span(A::ABS_MT_POSITION_X), span(A::ABS_MT_POSITION_Y));
    let res = |a: A| abs[a.0 as usize].resolution as f64;
    let (rx_, ry_) = (res(A::ABS_MT_POSITION_X), res(A::ABS_MT_POSITION_Y));
    let mm = if rx_ > 0.0 && ry_ > 0.0 { (sx.1 / rx_, sy.1 / ry_) } else { panel_mm() };
    let slot = abs[A::ABS_MT_SLOT.0 as usize].value; // told only when it changes
    Some((dev, Decoder::new(sx, sy, slot), mm))
}

/// Grabs the touchscreen named `name` and reads it on its own thread. Also returns the panel's size (find).
pub fn open(name: &str) -> Option<(Receiver<Frame>, (f64, f64))> {
    let (mut dev, decoder, mm) = find(name)?;
    if let Err(e) = dev.grab() {
        eprintln!("hingeboard: cannot grab {name}: {e}");
        return None;
    }
    let (tx, rx) = channel();
    std::thread::spawn(move || read(dev, decoder, tx));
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

fn read(mut dev: Device, mut decoder: Decoder, tx: Sender<Frame>) {
    loop {
        let Ok(events) = dev.fetch_events() else { return };
        for frame in events.filter_map(|ev| decoder.feed(&ev)) {
            if tx.send(frame).is_err() {
                return;
            }
        }
    }
}

/// Multitouch protocol B: slots, a tracking id per finger (-1 = lifted), positions; a frame at each SYN_REPORT.
pub struct Decoder {
    span: (Span, Span),
    pos: [(f64, f64); SLOTS],
    down: [bool; SLOTS],
    was: [bool; SLOTS],
    moved: [bool; SLOTS],
    /// A new finger took the slot within one frame.
    replaced: [bool; SLOTS],
    ids: [i32; SLOTS],
    slot: usize,
}

fn slot_index(v: i32) -> usize {
    (v.max(0) as usize).min(SLOTS - 1)
}

impl Decoder {
    pub fn new(sx: Span, sy: Span, slot: i32) -> Self {
        let no = [false; SLOTS];
        let pos = [(0.0, 0.0); SLOTS];
        Decoder {
            span: (sx, sy),
            pos,
            down: no,
            was: no,
            moved: no,
            replaced: no,
            ids: [-1; SLOTS],
            slot: slot_index(slot),
        }
    }

    /// Whether a finger is on the panel.
    pub fn busy(&self) -> bool {
        self.down.contains(&true)
    }

    /// Forgets every finger: their lifting got lost. Slot and places stay, the kernel tells them only when they change.
    pub fn clear(&mut self) {
        (self.down, self.was) = ([false; SLOTS], [false; SLOTS]);
    }

    pub fn feed(&mut self, ev: &InputEvent) -> Option<Frame> {
        let (v, i, (sx, sy)) = (ev.value(), self.slot, self.span);
        match ev.kind() {
            K::AbsAxis(A::ABS_MT_SLOT) => self.slot = slot_index(v),
            K::AbsAxis(A::ABS_MT_TRACKING_ID) => {
                self.replaced[i] |= self.was[i] && v >= 0 && v != self.ids[i];
                (self.ids[i], self.down[i]) = (v, v >= 0);
            }
            K::AbsAxis(A::ABS_MT_POSITION_X) => (self.pos[i].0, self.moved[i]) = ((v as f64 - sx.0) / sx.1, true),
            K::AbsAxis(A::ABS_MT_POSITION_Y) => (self.pos[i].1, self.moved[i]) = ((v as f64 - sy.0) / sy.1, true),
            K::Synchronization(_) => {
                let fingers = self.changes();
                return (!fingers.is_empty()).then(|| Frame { at: ev.timestamp(), fingers });
            }
            _ => {}
        }
        None
    }

    fn changes(&mut self) -> Vec<Finger> {
        let mut fingers = Vec::new();
        for i in 0..SLOTS {
            if std::mem::take(&mut self.replaced[i]) && self.down[i] {
                fingers.push(Finger::Up(i));
                self.was[i] = false;
            }
            let (x, y) = self.pos[i];
            fingers.extend(match (self.was[i], self.down[i]) {
                (false, true) => Some(Finger::Down(i, x, y)),
                (true, true) if self.moved[i] => Some(Finger::Move(i, x, y)),
                (true, false) => Some(Finger::Up(i)),
                _ => None,
            });
            (self.was[i], self.moved[i]) = (self.down[i], false);
        }
        fingers
    }
}

/// Feeds the grabbed fingers into the window's touch handling (begin/update/end, ids apart from GTK's) every 8 ms.
/// Falls back to GTK's touches if the grab fails.
pub fn attach(st: &Rc<RefCell<State>>, area: &gtk::DrawingArea, win: &gtk::ApplicationWindow) {
    let Ok(name) = std::env::var("HINGEBOARD_TOUCH") else { return };
    let Some((rx, _)) = open(&name) else { return };
    let (st, area, win) = (st.clone(), area.clone(), win.clone());
    glib::timeout_add_local(std::time::Duration::from_millis(8), move || {
        for frame in rx.try_iter() {
            feed(&st, &area, &win, frame);
        }
        glib::ControlFlow::Continue
    });
}

/// One frame of grabbed fingers into the window's touch handling.
pub fn feed(st: &Rc<RefCell<State>>, area: &gtk::DrawingArea, win: &gtk::ApplicationWindow, frame: Frame) {
    let (aw, ah) = (area.width() as f64, area.height() as f64);
    let rot = st.borrow().rotate;
    let at = |x: f64, y: f64| crate::app::unrotate(rot, aw, ah, x * aw, y * ah);
    for f in frame.fingers {
        match f {
            Finger::Down(i, x, y) => {
                let (x, y) = at(x, y);
                crate::app::begin(st, area, win, ID + i, x, y)
            }
            Finger::Move(i, x, y) => {
                let (x, y) = at(x, y);
                crate::app::update(st, ID + i, x, y)
            }
            Finger::Up(i) => crate::app::end(st, ID + i),
        }
    }
    area.queue_draw();
}

/// Finger ids for grabbed touches (GTK's are pointers, far from these).
pub const ID: usize = 1;
