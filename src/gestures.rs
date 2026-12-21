//! Hingeboard's own trackpad gestures (Bryson 2026-12-21: "the trackpad is 100% owned by hingeboard"; "I want the
//! trackpad to feel exactly like the mac"): the panel's fingers in, finished pointer actions out, the same on every
//! compositor. Pure: millimetres and seconds in (trackpad.rs measures the panel), `Out` actions back; the tunables and
//! the Mac-style curves are gestures_cfg.rs; tested in gestures_tests.rs.
//!
//! As on a Mac trackpad: one finger moves the pointer (precise when slow, far when fast), a resting thumb is ignored,
//! a tap clicks, a tap then a touch that moves drags, two fingers scroll the content their way (faster on a flick,
//! then a glide), two fingers apart / together zoom, a two-finger tap right-clicks, a three-finger tap middle-clicks,
//! and three fingers drag when that is switched on.
pub use crate::gestures_cfg::Config;

#[derive(Clone, Copy, Debug, PartialEq)]
pub enum Btn {
    Left,
    Right,
    Middle,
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
}

#[derive(Clone, Copy, PartialEq)]
enum Mode {
    Undecided,
    Scroll,
    Pinch,
    /// One finger rests (a thumb), the finger with this id moves the pointer.
    Rest(usize),
    /// Three fingers drag (Config::three_finger_drag).
    Drag3,
}

struct Finger {
    id: usize,
    start: (f64, f64),
    pos: (f64, f64),
}

pub struct Engine {
    cfg: Config,
    fingers: Vec<Finger>,
    t0: f64,
    last_t: f64,
    /// The time between touchscreen frames (every finger of one frame arrives at the same t).
    frame_dt: f64,
    same_frame: bool,
    most: usize,
    moved: bool,
    mode: Mode,
    last_tap: Option<f64>,
    drag_armed: bool,
    dragging: bool,
    acc: (f64, f64),
    speed: f64,
    pinch_acc: f64,
    vel: (f64, f64),
    glide: Option<(f64, f64)>,
}

fn travel(f: &Finger) -> f64 {
    (f.pos.0 - f.start.0).hypot(f.pos.1 - f.start.1)
}

impl Engine {
    pub fn new(cfg: Config) -> Self {
        Engine {
            cfg,
            fingers: Vec::new(),
            t0: 0.0,
            last_t: 0.0,
            frame_dt: 0.008,
            same_frame: false,
            most: 0,
            moved: false,
            mode: Mode::Undecided,
            last_tap: None,
            drag_armed: false,
            dragging: false,
            acc: (0.0, 0.0),
            speed: 0.0,
            pinch_acc: 0.0,
            vel: (0.0, 0.0),
            glide: None,
        }
    }

    pub fn down(&mut self, id: usize, x: f64, y: f64, t: f64) -> Vec<Out> {
        self.glide = None;
        if self.fingers.is_empty() {
            (self.t0, self.most, self.moved, self.mode) = (t, 0, false, Mode::Undecided);
            self.drag_armed = self.last_tap.is_some_and(|tap| t - tap < self.cfg.drag_gap_s);
            (self.acc, self.speed, self.pinch_acc, self.vel) = ((0.0, 0.0), 0.0, 0.0, (0.0, 0.0));
        }
        self.fingers.retain(|f| f.id != id);
        self.fingers.push(Finger { id, start: (x, y), pos: (x, y) });
        self.most = self.most.max(self.fingers.len());
        if self.fingers.len() >= 2 && self.mode != Mode::Drag3 {
            self.mode = Mode::Undecided;
        }
        self.last_t = t;
        Vec::new()
    }

    pub fn moved(&mut self, id: usize, x: f64, y: f64, t: f64) -> Vec<Out> {
        let (before, centre0) = (self.layout(), self.centre());
        let Some(f) = self.fingers.iter_mut().find(|f| f.id == id) else { return Vec::new() };
        let d = (x - f.pos.0, y - f.pos.1);
        f.pos = (x, y);
        if travel(f) > self.cfg.tap_mm {
            self.moved = true;
        }
        // speeds per touchscreen frame: the second finger of a frame comes at the same time as the first
        self.same_frame = t - self.last_t < 0.002;
        if !self.same_frame {
            self.frame_dt = (t - self.last_t).clamp(0.002, 0.05);
            self.last_t = t;
        }
        let dt = self.frame_dt;
        match (self.fingers.len(), self.mode) {
            (1, _) if self.most == 1 => self.point(d, dt),
            (2, Mode::Rest(mover)) if mover == id => self.point(d, dt),
            (2, Mode::Rest(_)) => Vec::new(),
            (2, _) => self.two(before, dt),
            (3, _) if self.cfg.three_finger_drag => self.three(centre0, dt),
            _ => Vec::new(),
        }
    }

    pub fn up(&mut self, id: usize, t: f64) -> Vec<Out> {
        self.fingers.retain(|f| f.id != id);
        if !self.fingers.is_empty() {
            return Vec::new();
        }
        self.last_t = t;
        if std::mem::take(&mut self.dragging) {
            self.last_tap = None;
            return vec![Out::Button(Btn::Left, false)];
        }
        let tap = !self.moved && t - self.t0 < self.cfg.tap_s;
        self.last_tap = None;
        let mut out = Vec::new();
        match (tap, self.most) {
            (true, 1) => {
                out.push(Out::Click(Btn::Left));
                self.last_tap = Some(t);
            }
            (true, 2) => out.push(Out::Click(Btn::Right)),
            (true, 3) => out.push(Out::Click(Btn::Middle)),
            _ => {}
        }
        if self.mode == Mode::Scroll && self.vel.0.hypot(self.vel.1) > self.cfg.glide_min * 4.0 {
            self.glide = Some(self.vel);
        }
        out
    }

    /// The glide after a flick; call it every frame.
    pub fn tick(&mut self, t: f64) -> Vec<Out> {
        let Some((vx, vy)) = self.glide else { return Vec::new() };
        let dt = (t - self.last_t).max(0.0);
        self.last_t = t;
        let k = (-dt / self.cfg.glide_s).exp();
        let (vx, vy) = (vx * k, vy * k);
        if vx.hypot(vy) < self.cfg.glide_min {
            self.glide = None;
            return Vec::new();
        }
        self.glide = Some((vx, vy));
        vec![Out::Scroll(vx * dt, vy * dt)]
    }

    /// Moves the pointer by `d` mm through the Mac-style curve (the speed smoothed so a shaky finger does not jump).
    fn point(&mut self, d: (f64, f64), dt: f64) -> Vec<Out> {
        let mut out = Vec::new();
        if self.drag_armed && self.moved && !self.dragging {
            self.dragging = true;
            out.push(Out::Button(Btn::Left, true));
        }
        if !self.same_frame {
            self.speed = 0.6 * self.speed + 0.4 * d.0.hypot(d.1) / dt;
        }
        let gain = self.cfg.pointer_gain(self.speed);
        self.acc = (self.acc.0 + d.0 * gain, self.acc.1 + d.1 * gain);
        if self.drag_armed && !self.dragging {
            return out; // hold the pointer still until the drag grabs, so it starts where the tap was
        }
        let (mx, my) = (self.acc.0.trunc(), self.acc.1.trunc());
        self.acc = (self.acc.0 - mx, self.acc.1 - my);
        if mx != 0.0 || my != 0.0 {
            out.push(Out::Move(mx as i32, my as i32));
        }
        out
    }

    /// The middle of all fingers.
    fn centre(&self) -> (f64, f64) {
        let n = self.fingers.len().max(1) as f64;
        let s = self.fingers.iter().fold((0.0, 0.0), |a, f| (a.0 + f.pos.0, a.1 + f.pos.1));
        (s.0 / n, s.1 / n)
    }

    /// Centre and spread of the first two fingers.
    fn layout(&self) -> Option<((f64, f64), f64)> {
        let [a, b] = [self.fingers.first()?, self.fingers.get(1)?];
        Some((((a.pos.0 + b.pos.0) / 2.0, (a.pos.1 + b.pos.1) / 2.0), (a.pos.0 - b.pos.0).hypot(a.pos.1 - b.pos.1)))
    }

    /// Two fingers: a resting thumb, a pinch or a scroll, decided once the fingers have clearly moved.
    fn decide_two(&mut self, c1: (f64, f64), s1: f64) {
        let (a, b) = (&self.fingers[0], &self.fingers[1]);
        let (ta, tb) = (travel(a), travel(b));
        let go = self.cfg.tap_mm * 1.5;
        if ta.min(tb) < self.cfg.rest_mm && ta.max(tb) > go {
            self.mode = Mode::Rest(if ta > tb { a.id } else { b.id });
            return;
        }
        let start_mid = ((a.start.0 + b.start.0) / 2.0, (a.start.1 + b.start.1) / 2.0);
        let start_spread = (a.start.0 - b.start.0).hypot(a.start.1 - b.start.1);
        let (spread, mid) = ((s1 - start_spread).abs(), (c1.0 - start_mid.0).hypot(c1.1 - start_mid.1));
        if spread.max(mid) > go {
            self.mode = if spread > mid { Mode::Pinch } else { Mode::Scroll };
        }
    }

    fn two(&mut self, before: Option<((f64, f64), f64)>, dt: f64) -> Vec<Out> {
        let (Some((c0, s0)), Some((c1, s1))) = (before, self.layout()) else { return Vec::new() };
        let (dc, ds) = ((c1.0 - c0.0, c1.1 - c0.1), s1 - s0);
        if self.mode == Mode::Undecided {
            self.decide_two(c1, s1);
        }
        match self.mode {
            Mode::Scroll => {
                if !self.same_frame {
                    self.speed = 0.6 * self.speed + 0.4 * dc.0.hypot(dc.1) / dt;
                }
                let k = self.cfg.scroll_gain(self.speed) * if self.cfg.natural { 1.0 } else { -1.0 };
                // natural: the content follows the fingers (fingers up = wheel down)
                let (h, v) = (-dc.0 * k, dc.1 * k);
                let v_now = (h / dt, v / dt);
                self.vel = if self.same_frame { (self.vel.0 + v_now.0, self.vel.1 + v_now.1) } else { v_now };
                vec![Out::Scroll(h, v)]
            }
            Mode::Pinch => {
                self.pinch_acc += ds;
                let steps = (self.pinch_acc / self.cfg.pinch_step_mm).trunc();
                self.pinch_acc -= steps * self.cfg.pinch_step_mm;
                if steps != 0.0 {
                    vec![Out::Zoom(steps as i32)]
                } else {
                    Vec::new()
                }
            }
            _ => Vec::new(),
        }
    }

    /// Three fingers drag: the button goes down once they have moved, the pointer follows their middle.
    fn three(&mut self, centre0: (f64, f64), dt: f64) -> Vec<Out> {
        let mut out = Vec::new();
        if !self.dragging {
            if !self.moved {
                return out;
            }
            (self.dragging, self.mode) = (true, Mode::Drag3);
            out.push(Out::Button(Btn::Left, true));
        }
        let c1 = self.centre();
        out.extend(self.point((c1.0 - centre0.0, c1.1 - centre0.1), dt));
        out
    }
}

#[cfg(test)]
#[path = "gestures_tests.rs"]
mod tests;
