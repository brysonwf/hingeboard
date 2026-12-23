//! Hingeboard's own trackpad gestures (Bryson 2026-12-21: "the trackpad is 100% owned by hingeboard"; "exactly like the
//! mac"; "needs to be perfect"): the panel's fingers in, finished pointer actions out, the same on every compositor.
//! Pure: whole touchscreen frames in millimetres and seconds in (trackpad.rs measures them), `Out` actions back. The
//! tunables and curves are gestures_cfg.rs, scrolling is scroll.rs, the tests gestures_tests.rs.
//!
//! One finger moves the pointer, a resting thumb is ignored, a tap clicks, a tap then a touch that moves drags, two
//! fingers scroll (with a glide after a flick) or zoom, a two-finger tap right-clicks, a three-finger tap
//! middle-clicks, three or four fingers swipe, and three fingers drag when that is switched on.
pub use crate::gestures_cfg::Config;
use crate::scroll::{blend, Scroller};

#[derive(Clone, Copy, Debug, PartialEq)]
pub enum Btn {
    Left,
    Right,
    Middle,
}

#[derive(Clone, Copy, Debug, PartialEq)]
pub enum Way {
    Up,
    Down,
    Left,
    Right,
}

#[derive(Clone, Copy, Debug, PartialEq)]
pub enum Out {
    /// Pointer move in pixels.
    Move(i32, i32),
    Button(Btn, bool),
    Click(Btn),
    /// Scroll in high-resolution units (120 = a notch): horizontal, vertical (wheel sense: + = up / right).
    Scroll(f64, f64),
    /// Zoom steps: + = in.
    Zoom(i32),
    /// Three or four fingers went this way: once per touch.
    Swipe(Way),
}

/// What one finger did in a frame; positions in mm.
#[derive(Clone, Copy, Debug)]
pub enum Change {
    Down(usize, f64, f64),
    Move(usize, f64, f64),
    Up(usize),
}

#[derive(Clone, Copy, PartialEq)]
enum Mode {
    Undecided,
    Scroll,
    Pinch,
    /// One finger rests (a thumb), the finger with this id moves the pointer.
    Rest(usize),
}

struct Finger {
    id: usize,
    start: (f64, f64),
    prev: (f64, f64),
    pos: (f64, f64),
}

impl Finger {
    fn step(&self) -> (f64, f64) {
        (self.pos.0 - self.prev.0, self.pos.1 - self.prev.1)
    }
    fn path(&self) -> (f64, f64) {
        (self.pos.0 - self.start.0, self.pos.1 - self.start.1)
    }
    fn travel(&self) -> f64 {
        self.path().0.hypot(self.path().1)
    }
}

pub struct Engine {
    pub cfg: Config,
    fingers: Vec<Finger>,
    /// First finger down, last frame.
    t0: f64,
    last_t: f64,
    /// The most fingers down at once in this touch.
    most: usize,
    /// A finger went further than a tap; the pointer has left the dead zone.
    moved: bool,
    started: bool,
    /// This touch stopped a glide: it does not click.
    quiet: bool,
    /// This touch was a swipe already.
    swiped: bool,
    mode: Mode,
    /// The left button is down; from a tap it goes up at `release_at` unless a touch comes back to drag.
    held: bool,
    after_tap: bool,
    release_at: Option<f64>,
    acc: (f64, f64),
    speed: f64,
    pinch_acc: f64,
    scroll: Scroller,
}

impl Engine {
    pub fn new(cfg: Config) -> Self {
        Engine {
            cfg,
            fingers: Vec::new(),
            t0: 0.0,
            last_t: 0.0,
            most: 0,
            moved: false,
            started: false,
            quiet: false,
            swiped: false,
            mode: Mode::Undecided,
            held: false,
            after_tap: false,
            release_at: None,
            acc: (0.0, 0.0),
            speed: 0.0,
            pinch_acc: 0.0,
            scroll: Scroller::default(),
        }
    }

    /// Whether tick() has something to do soon (a glide, a click to finish).
    pub fn busy(&self) -> bool {
        self.scroll.gliding() || self.release_at.is_some()
    }

    /// One touchscreen frame: all fingers move together, then fingers land and lift.
    pub fn frame(&mut self, changes: &[Change], t: f64) -> Vec<Out> {
        let mut out = self.tick(t);
        let dt = (t - self.last_t).clamp(0.002, 0.05);
        self.last_t = t;
        for c in changes {
            if let Change::Move(id, x, y) = *c {
                self.fingers.iter_mut().filter(|f| f.id == id).for_each(|f| f.pos = (x, y));
            }
        }
        self.motion(dt, t, &mut out);
        self.fingers.iter_mut().for_each(|f| f.prev = f.pos);
        for c in changes {
            match *c {
                Change::Up(id) => self.up(id, t, &mut out),
                Change::Down(id, x, y) => self.down(id, (x, y), t, &mut out),
                Change::Move(..) => {}
            }
        }
        out
    }

    /// What happens without the fingers: the glide, and the end of a tap's click.
    pub fn tick(&mut self, t: f64) -> Vec<Out> {
        let mut out = Vec::new();
        if self.release_at.is_some_and(|r| t >= r) {
            self.release(&mut out);
        }
        out.extend(self.scroll.tick(&self.cfg, t).map(|(h, v)| Out::Scroll(h, v)));
        out
    }

    fn release(&mut self, out: &mut Vec<Out>) {
        self.release_at = None;
        if std::mem::take(&mut self.held) {
            out.push(Out::Button(Btn::Left, false));
        }
    }

    fn down(&mut self, id: usize, p: (f64, f64), t: f64, out: &mut Vec<Out>) {
        if self.fingers.is_empty() {
            (self.t0, self.most, self.moved, self.started, self.swiped) = (t, 0, false, false, false);
            (self.acc, self.speed, self.pinch_acc) = ((0.0, 0.0), 0.0, 0.0);
            self.quiet = self.scroll.stop();
            // back within the gap after a tap: the button stays down, this touch drags (or taps again)
            (self.after_tap, self.release_at) = (self.held, None);
        }
        self.fingers.push(Finger { id, start: p, prev: p, pos: p });
        self.most = self.most.max(self.fingers.len());
        if self.fingers.len() >= 2 {
            if std::mem::take(&mut self.after_tap) && !self.moved {
                self.release(out); // a tap, then two fingers: not a drag
            }
            self.mode = Mode::Undecided;
            self.fingers.iter_mut().for_each(|f| f.start = f.pos);
        }
    }

    fn up(&mut self, id: usize, t: f64, out: &mut Vec<Out>) {
        self.fingers.retain(|f| f.id != id);
        if !self.fingers.is_empty() {
            return;
        }
        let tap = !self.moved && t - self.t0 < self.cfg.tap_s;
        if self.held {
            self.release(out);
            if !(tap && self.after_tap) {
                return;
            }
        }
        match (tap, self.most) {
            (true, 1) if self.quiet => {}
            (true, 1) if self.cfg.tap_drag => {
                out.push(Out::Button(Btn::Left, true));
                (self.held, self.release_at) = (true, Some(t + self.cfg.drag_gap_s));
            }
            (true, 1) => out.push(Out::Click(Btn::Left)),
            (true, 2) => out.push(Out::Click(Btn::Right)),
            (true, 3) => out.push(Out::Click(Btn::Middle)),
            _ => {}
        }
        if self.most >= 2 && self.mode == Mode::Scroll {
            self.scroll.lift(&self.cfg, t);
        }
        self.mode = Mode::Undecided;
    }

    fn motion(&mut self, dt: f64, t: f64, out: &mut Vec<Out>) {
        self.moved |= self.fingers.iter().any(|f| f.travel() > self.cfg.tap_mm);
        match self.fingers.len() {
            1 if self.most == 1 => {
                // the small roll of a finger landing or tapping does not move the pointer
                let dead = if self.held { self.cfg.tap_mm } else { self.cfg.dead_mm };
                self.started |= self.fingers[0].travel() > dead;
                if self.started {
                    self.point(self.fingers[0].step(), dt, out);
                }
            }
            2 if !self.held => self.two(dt, t, out), // held: a three-finger drag losing a finger
            3 if self.cfg.three_finger_drag && self.moved => {
                if !self.held {
                    self.held = true;
                    out.push(Out::Button(Btn::Left, true));
                }
                self.point(self.middle_step(), dt, out);
            }
            3 | 4 if !self.held && !self.swiped => self.swipe(out),
            _ => {}
        }
    }

    /// All fingers together far enough, clearly up, down, left or right.
    fn swipe(&mut self, out: &mut Vec<Out>) {
        let n = self.fingers.len() as f64;
        let (x, y) = self.fingers.iter().map(Finger::path).fold((0.0, 0.0), |a, p| (a.0 + p.0 / n, a.1 + p.1 / n));
        let way = match (x.abs() > 1.5 * y.abs(), y.abs() > 1.5 * x.abs()) {
            (true, _) if x < 0.0 => Way::Left,
            (true, _) => Way::Right,
            (_, true) if y < 0.0 => Way::Up,
            (_, true) => Way::Down,
            _ => return,
        };
        if x.hypot(y) > self.cfg.swipe_mm {
            self.swiped = true;
            out.push(Out::Swipe(way));
        }
    }

    /// Moves the pointer by `d` mm through the Mac-style curve; the finger's speed is averaged over about 20 ms.
    fn point(&mut self, d: (f64, f64), dt: f64, out: &mut Vec<Out>) {
        self.speed += (d.0.hypot(d.1) / dt - self.speed) * blend(dt, 0.02);
        let gain = self.cfg.pointer_send(self.speed);
        self.acc = (self.acc.0 + d.0 * gain, self.acc.1 + d.1 * gain);
        let (mx, my) = (self.acc.0.trunc(), self.acc.1.trunc());
        self.acc = (self.acc.0 - mx, self.acc.1 - my);
        if mx != 0.0 || my != 0.0 {
            out.push(Out::Move(mx as i32, my as i32));
        }
    }

    /// How far the middle of all fingers moved in this frame.
    fn middle_step(&self) -> (f64, f64) {
        let n = self.fingers.len().max(1) as f64;
        let s = self.fingers.iter().map(Finger::step).fold((0.0, 0.0), |a, d| (a.0 + d.0, a.1 + d.1));
        (s.0 / n, s.1 / n)
    }

    /// Two fingers: a scroll (both go the same way), a pinch (apart or together) or a resting thumb.
    fn decide(&mut self) {
        let (a, b) = (&self.fingers[0], &self.fingers[1]);
        let (pa, pb, lo, hi) = (a.path(), b.path(), a.travel().min(b.travel()), a.travel().max(b.travel()));
        let same_way = pa.0 * pb.0 + pa.1 * pb.1 > 0.0;
        let gap = |p: (f64, f64), q: (f64, f64)| (p.0 - q.0).hypot(p.1 - q.1);
        self.mode = match self.mode {
            // a thumb that joins in after all
            Mode::Rest(_) if same_way && lo > 1.0 && lo > 0.35 * hi => Mode::Scroll,
            Mode::Undecided if lo < self.cfg.rest_mm && hi > self.cfg.rest_go_mm => {
                Mode::Rest(if a.travel() > b.travel() { a.id } else { b.id })
            }
            Mode::Undecided if same_way && lo > self.cfg.scroll_go_mm => Mode::Scroll,
            Mode::Undecided
                if !same_way && (gap(a.pos, b.pos) - gap(a.start, b.start)).abs() > self.cfg.pinch_go_mm =>
            {
                Mode::Pinch
            }
            m => m,
        };
    }

    fn two(&mut self, dt: f64, t: f64, out: &mut Vec<Out>) {
        self.decide();
        match self.mode {
            Mode::Rest(id) => {
                if let Some(d) = self.fingers.iter().find(|f| f.id == id).map(Finger::step) {
                    self.point(d, dt, out);
                }
            }
            Mode::Scroll => {
                let (h, v) = self.scroll.by(&self.cfg, self.middle_step(), dt, t);
                if h != 0.0 || v != 0.0 {
                    out.push(Out::Scroll(h, v));
                }
            }
            Mode::Pinch => {
                let (a, b) = (&self.fingers[0], &self.fingers[1]);
                let gap = |p: (f64, f64), q: (f64, f64)| (p.0 - q.0).hypot(p.1 - q.1);
                self.pinch_acc += gap(a.pos, b.pos) - gap(a.prev, b.prev);
                let steps = (self.pinch_acc / self.cfg.pinch_step_mm).trunc();
                self.pinch_acc -= steps * self.cfg.pinch_step_mm;
                if steps != 0.0 {
                    out.push(Out::Zoom(steps as i32));
                }
            }
            Mode::Undecided => {}
        }
    }
}

#[cfg(test)]
#[path = "gestures_tests.rs"]
mod tests;
