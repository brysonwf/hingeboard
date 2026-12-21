//! Two-finger scrolling (gestures.rs): the fingers' millimetres to scroll units, straight lines kept straight, and the
//! glide after a flick. Pure, like the engine.
use crate::gestures_cfg::Config;

#[derive(Default)]
pub struct Scroller {
    speed: f64,
    /// Units per second, averaged over the last frames: what a flick glides on with.
    vel: (f64, f64),
    /// Recent travel per axis, fading: the axis that clearly leads owns the scroll.
    lead: (f64, f64),
    last: f64,
    gliding: bool,
}

/// How far a running average moves towards a new value in `dt` with time constant `tau`.
pub fn blend(dt: f64, tau: f64) -> f64 {
    1.0 - (-dt / tau).exp()
}

impl Scroller {
    /// A finger came down: the glide ends. True if there was one (that touch only stops it, it does not click).
    pub fn stop(&mut self) -> bool {
        let was = self.gliding;
        *self = Scroller::default();
        was
    }

    /// The fingers' middle moved `d` mm in `dt`: scroll units (wheel sense, + = up / right).
    pub fn by(&mut self, cfg: &Config, d: (f64, f64), dt: f64, t: f64) -> (f64, f64) {
        let fade = (-dt / 0.3).exp();
        self.lead = (self.lead.0 * fade + d.0.abs(), self.lead.1 * fade + d.1.abs());
        let d = if self.lead.1 > 2.0 * self.lead.0 {
            (0.0, d.1)
        } else if self.lead.0 > 2.0 * self.lead.1 {
            (d.0, 0.0)
        } else {
            d
        };
        let now = d.0.hypot(d.1) / dt;
        self.speed += (now - self.speed) * blend(dt, 0.02);
        let k = cfg.scroll_gain(self.speed) * if cfg.natural { 1.0 } else { -1.0 };
        // natural: the content follows the fingers (fingers up = wheel down)
        let out = (-d.0 * k, d.1 * k);
        let a = blend(dt, 0.025);
        self.vel = (self.vel.0 + (out.0 / dt - self.vel.0) * a, self.vel.1 + (out.1 / dt - self.vel.1) * a);
        if out != (0.0, 0.0) {
            self.last = t;
        }
        out
    }

    /// The fingers lifted: glide on after a flick, but not after they stopped first.
    pub fn lift(&mut self, cfg: &Config, t: f64) {
        self.gliding = t - self.last < cfg.flick_s && self.vel.0.hypot(self.vel.1) > cfg.glide_min * 4.0;
        self.last = t;
    }

    pub fn gliding(&self) -> bool {
        self.gliding
    }

    /// The glide's next piece, if there is one.
    pub fn tick(&mut self, cfg: &Config, t: f64) -> Option<(f64, f64)> {
        if !self.gliding {
            return None;
        }
        let k = (-(t - self.last).max(0.0) / cfg.glide_s).exp();
        self.last = t;
        let (v, far) = (self.vel, cfg.glide_s * (1.0 - k));
        self.vel = (v.0 * k, v.1 * k);
        self.gliding = self.vel.0.hypot(self.vel.1) > cfg.glide_min;
        Some((v.0 * far, v.1 * far))
    }
}
