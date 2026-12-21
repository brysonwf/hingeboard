//! Hingeboard's own trackpad gestures (Bryson 2026-12-21: "the trackpad is 100% owned by hingeboard"): the panel's
//! fingers in, finished pointer actions out, the same on every compositor. Pure: millimetres and seconds in (the glue
//! in trackpad.rs measures the panel), `Out` actions back; tested in gestures_tests.rs.
//!
//! As on a Mac trackpad: one finger moves the pointer (faster moves go further), a tap clicks, a tap then a touch
//! that moves drags, two fingers scroll the content the way they move (with a glide after a flick), two fingers
//! apart / together zoom, a two-finger tap right-clicks and a three-finger tap middle-clicks.

/// The tunables, in millimetres and seconds.
pub struct Config {
    /// Pointer pixels per millimetre at slow speed.
    pub px_per_mm: f64,
    /// Speed (mm/s) at which the pointer goes twice as far, and the most it is multiplied by.
    pub accel_mm_s: f64,
    pub accel_max: f64,
    /// A tap: shorter than this, and no finger travels further than tap_mm.
    pub tap_s: f64,
    pub tap_mm: f64,
    /// A touch this soon after a tap that then moves is a drag.
    pub drag_gap_s: f64,
    /// Scroll units (120 = one wheel notch) per millimetre the fingers move.
    pub scroll_per_mm: f64,
    /// Fingers this much further apart or closer = one zoom step.
    pub pinch_step_mm: f64,
    /// The glide after a flick: how fast it fades (seconds to about a third) and where it stops (units/s).
    pub glide_s: f64,
    pub glide_min: f64,
}

impl Default for Config {
    fn default() -> Self {
        Config {
            px_per_mm: 7.0,
            accel_mm_s: 60.0,
            accel_max: 4.0,
            tap_s: 0.22,
            tap_mm: 2.0,
            drag_gap_s: 0.28,
            scroll_per_mm: 14.0,
            pinch_step_mm: 9.0,
            glide_s: 0.35,
            glide_min: 40.0,
        }
    }
}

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
    most: usize,
    moved: bool,
    mode: Mode,
    last_tap: Option<f64>,
    drag_armed: bool,
    dragging: bool,
    acc: (f64, f64),
    pinch_acc: f64,
    vel: (f64, f64),
    glide: Option<(f64, f64)>,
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
            mode: Mode::Undecided,
            last_tap: None,
            drag_armed: false,
            dragging: false,
            acc: (0.0, 0.0),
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
            (self.acc, self.pinch_acc, self.vel) = ((0.0, 0.0), 0.0, (0.0, 0.0));
        }
        self.fingers.retain(|f| f.id != id);
        self.fingers.push(Finger { id, start: (x, y), pos: (x, y) });
        self.most = self.most.max(self.fingers.len());
        if self.fingers.len() >= 2 {
            self.mode = Mode::Undecided;
        }
        self.last_t = t;
        Vec::new()
    }

    pub fn moved(&mut self, id: usize, x: f64, y: f64, t: f64) -> Vec<Out> {
        let before = self.layout();
        let Some(f) = self.fingers.iter_mut().find(|f| f.id == id) else { return Vec::new() };
        let d = (x - f.pos.0, y - f.pos.1);
        f.pos = (x, y);
        if (x - f.start.0).hypot(y - f.start.1) > self.cfg.tap_mm {
            self.moved = true;
        }
        let dt = (t - self.last_t).max(0.001);
        self.last_t = t;
        match self.fingers.len() {
            1 if self.most == 1 => self.point(d, dt),
            2 => self.two(before, dt),
            _ => Vec::new(),
        }
    }

    pub fn up(&mut self, id: usize, t: f64) -> Vec<Out> {
        self.fingers.retain(|f| f.id != id);
        if !self.fingers.is_empty() {
            return Vec::new();
        }
        let mut out = Vec::new();
        if std::mem::take(&mut self.dragging) {
            out.push(Out::Button(Btn::Left, false));
            self.last_tap = None;
            return out;
        }
        let tap = !self.moved && t - self.t0 < self.cfg.tap_s;
        self.last_tap = None;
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
        self.last_t = t;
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

    fn point(&mut self, d: (f64, f64), dt: f64) -> Vec<Out> {
        let mut out = Vec::new();
        if self.drag_armed && self.moved && !self.dragging {
            self.dragging = true;
            out.push(Out::Button(Btn::Left, true));
        }
        let speed = d.0.hypot(d.1) / dt;
        let gain = self.cfg.px_per_mm * (1.0 + (speed / self.cfg.accel_mm_s).min(self.cfg.accel_max - 1.0));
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

    /// Centre and spread of the first two fingers.
    fn layout(&self) -> Option<((f64, f64), f64)> {
        let [a, b] = [self.fingers.first()?, self.fingers.get(1)?];
        Some((((a.pos.0 + b.pos.0) / 2.0, (a.pos.1 + b.pos.1) / 2.0), (a.pos.0 - b.pos.0).hypot(a.pos.1 - b.pos.1)))
    }

    fn two(&mut self, before: Option<((f64, f64), f64)>, dt: f64) -> Vec<Out> {
        let (Some((c0, s0)), Some((c1, s1))) = (before, self.layout()) else { return Vec::new() };
        let (dc, ds) = ((c1.0 - c0.0, c1.1 - c0.1), s1 - s0);
        if self.mode == Mode::Undecided {
            // pinch when the spread changed more than the middle moved, scroll otherwise
            let (a, b) = (&self.fingers[0], &self.fingers[1]);
            let start_mid = ((a.start.0 + b.start.0) / 2.0, (a.start.1 + b.start.1) / 2.0);
            let start_spread = (a.start.0 - b.start.0).hypot(a.start.1 - b.start.1);
            let (spread, travel) = ((s1 - start_spread).abs(), (c1.0 - start_mid.0).hypot(c1.1 - start_mid.1));
            if spread.max(travel) > self.cfg.tap_mm * 1.5 {
                self.mode = if spread > travel { Mode::Pinch } else { Mode::Scroll };
            }
        }
        match self.mode {
            Mode::Scroll => {
                // natural: the content follows the fingers (fingers up = wheel down)
                let (h, v) = (-dc.0 * self.cfg.scroll_per_mm, dc.1 * self.cfg.scroll_per_mm);
                self.vel = (h / dt, v / dt);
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
            Mode::Undecided => Vec::new(),
        }
    }
}

#[cfg(test)]
#[path = "gestures_tests.rs"]
mod tests;
