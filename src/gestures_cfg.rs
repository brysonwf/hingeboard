//! The trackpad's tunables and its Mac-style curves (gestures.rs uses them). Bryson 2026-12-21: "I want the trackpad
//! to feel exactly like the mac". The owner's choices live in ~/.config/hingeboard/trackpad.conf, like the Trackpad
//! pane of macOS's settings:
//!   speed = 1.0              tracking speed, 0.3 (slow) .. 3.0 (fast)
//!   natural = on             natural scrolling (the content follows the fingers)
//!   tap_drag = on            tap, then touch and move = drag; off: taps click at once, without the short wait
//!   three_finger_drag = off  drag with three fingers (macOS: Accessibility > Pointer Control)

/// The tunables, in millimetres and seconds.
pub struct Config {
    /// Pointer pixels per millimetre at a medium speed (scaled by the tracking speed).
    pub px_per_mm: f64,
    /// The pointer curve: gain from `gain_lo` (slow, precise) up to `gain_hi` (fast) times px_per_mm, half way at
    /// `curve_mm_s` (finger speed, mm/s), the shape of macOS's trackpad acceleration.
    pub gain_lo: f64,
    pub gain_hi: f64,
    pub curve_mm_s: f64,
    /// A tap: shorter than this, and no finger travels further than tap_mm.
    pub tap_s: f64,
    pub tap_mm: f64,
    /// The pointer starts to move once the finger has gone this far.
    pub dead_mm: f64,
    /// A tap keeps the button down this long: a touch that comes back within it drags (one press, not a double click).
    pub drag_gap_s: f64,
    /// Scroll units (120 = one wheel notch) per millimetre at slow speed; flicks scroll up to scroll_max times more.
    pub scroll_per_mm: f64,
    pub scroll_max: f64,
    /// Two fingers: a scroll starts when both went this far the same way, a pinch when their gap changed this much.
    pub scroll_go_mm: f64,
    pub pinch_go_mm: f64,
    /// Fingers this much further apart or closer = one zoom step.
    pub pinch_step_mm: f64,
    /// The glide after a flick: velocity falls to about a third in glide_s; it stops under glide_min (units/s).
    pub glide_s: f64,
    pub glide_min: f64,
    /// Fingers that lay still this long before lifting do not glide.
    pub flick_s: f64,
    /// A finger that moved less than rest_mm while the other went rest_go_mm is a resting thumb.
    pub rest_mm: f64,
    pub rest_go_mm: f64,
    pub natural: bool,
    pub tap_drag: bool,
    pub three_finger_drag: bool,
}

impl Default for Config {
    fn default() -> Self {
        Config {
            px_per_mm: 6.0,
            gain_lo: 0.45,
            gain_hi: 3.6,
            curve_mm_s: 90.0,
            tap_s: 0.22,
            tap_mm: 2.0,
            dead_mm: 0.3,
            drag_gap_s: 0.18,
            scroll_per_mm: 12.0,
            scroll_max: 3.0,
            scroll_go_mm: 0.5,
            pinch_go_mm: 2.5,
            pinch_step_mm: 9.0,
            glide_s: 0.33,
            glide_min: 40.0,
            flick_s: 0.08,
            rest_mm: 0.3,
            rest_go_mm: 1.5,
            natural: true,
            tap_drag: true,
            three_finger_drag: false,
        }
    }
}

impl Config {
    /// Pointer pixels per mm at finger speed `v` (mm/s): flat and low when slow, rising smoothly, flat again when fast.
    pub fn pointer_gain(&self, v: f64) -> f64 {
        let s = (v / self.curve_mm_s).powf(1.6);
        self.px_per_mm * (self.gain_lo + (self.gain_hi - self.gain_lo) * s / (1.0 + s))
    }

    /// Scroll units per mm at finger speed `v`: 1:1 feel when slow, up to scroll_max times on a flick.
    pub fn scroll_gain(&self, v: f64) -> f64 {
        let s = (v / (2.0 * self.curve_mm_s)).powf(1.4);
        self.scroll_per_mm * (1.0 + (self.scroll_max - 1.0) * s / (1.0 + s))
    }

    /// The defaults with the owner's trackpad.conf on top (unknown keys and bad values are skipped).
    pub fn with_file(text: &str) -> Self {
        let mut c = Config::default();
        for (k, v) in text.lines().filter_map(|l| l.split('#').next()?.split_once('=')) {
            let (k, v) = (k.trim(), v.trim());
            let on = matches!(v, "on" | "true" | "yes" | "1");
            match k {
                "speed" => {
                    if let Ok(s) = v.parse::<f64>() {
                        c.px_per_mm *= s.clamp(0.3, 3.0);
                    }
                }
                "natural" => c.natural = on,
                "tap_drag" => c.tap_drag = on,
                "three_finger_drag" => c.three_finger_drag = on,
                _ => {}
            }
        }
        c
    }

    /// ~/.config/hingeboard/trackpad.conf, or the defaults.
    pub fn load() -> Self {
        let base = std::env::var("XDG_CONFIG_HOME")
            .unwrap_or_else(|_| format!("{}/.config", std::env::var("HOME").unwrap_or_default()));
        Config::with_file(&std::fs::read_to_string(format!("{base}/hingeboard/trackpad.conf")).unwrap_or_default())
    }
}
