//! Where everything sits on the keyboard panel, and what a touch point hits. Laptop layout: a bar on top, the keys
//! (or the gamepad) in the middle, a trackpad below, as on a laptop's lower half.
use crate::layout::ROWS;
use evdev::Key;

#[derive(Clone, Copy, Debug, PartialEq)]
pub struct Rect {
    pub x: f64,
    pub y: f64,
    pub w: f64,
    pub h: f64,
}

impl Rect {
    pub fn contains(&self, px: f64, py: f64) -> bool {
        px >= self.x && px < self.x + self.w && py >= self.y && py < self.y + self.h
    }
}

#[derive(Clone, Copy, Debug, PartialEq)]
pub enum Bar {
    LeftClick,
    RightClick,
    Mode,
    Exit,
}

pub const BAR: [(Bar, &str); 4] = [(Bar::LeftClick, "L click"), (Bar::RightClick, "R click"),
                                   (Bar::Mode, "Keys / Pad"), (Bar::Exit, "Exit")];

/// A gamepad control: arrows (the D-pad sends arrow keys, as Doom and most games expect) or a pad button.
#[derive(Clone, Copy, Debug, PartialEq)]
pub enum PadCtl {
    Arrow(Key),
    Button(Key),
}

#[derive(Clone, Copy, Debug, PartialEq)]
pub enum Hit {
    Bar(Bar),
    Key(usize, usize),
    Pad(PadCtl),
    /// A floating thumbstick: 0 = left, 1 = right (wherever the thumb lands off the buttons).
    Stick(u8),
    Trackpad,
    Nothing,
}

pub struct Scene {
    pub bar: Rect,
    pub keys: Rect,
    pub trackpad: Rect,
}

pub const PAD: [(PadCtl, &str, f64, f64); 12] = [
    (PadCtl::Arrow(Key::KEY_UP), "^", 0.20, 0.30), (PadCtl::Arrow(Key::KEY_DOWN), "v", 0.20, 0.70),
    (PadCtl::Arrow(Key::KEY_LEFT), "<", 0.11, 0.50), (PadCtl::Arrow(Key::KEY_RIGHT), ">", 0.29, 0.50),
    (PadCtl::Button(Key::BTN_NORTH), "Y", 0.80, 0.30), (PadCtl::Button(Key::BTN_SOUTH), "A", 0.80, 0.70),
    (PadCtl::Button(Key::BTN_WEST), "X", 0.71, 0.50), (PadCtl::Button(Key::BTN_EAST), "B", 0.89, 0.50),
    (PadCtl::Button(Key::BTN_TL), "L", 0.08, 0.14), (PadCtl::Button(Key::BTN_TR), "R", 0.92, 0.14),
    (PadCtl::Button(Key::BTN_SELECT), "Select", 0.42, 0.15), (PadCtl::Button(Key::BTN_START), "Start", 0.58, 0.15),
];

/// A thumbstick's travel, as a fraction of the gamepad area's height.
pub const STICK_R: f64 = 0.17;

impl Scene {
    pub fn stick_radius(&self) -> f64 {
        self.keys.h * STICK_R
    }

    /// `pad_mode`: the gamepad takes the keys' place and the trackpad's too (both hands on the controls).
    pub fn new(w: f64, h: f64, pad_mode: bool) -> Self {
        let bar_h = (h * 0.09).max(40.0);
        let rest = h - bar_h;
        let keys_h = if pad_mode { rest } else { rest * 0.62 };
        Scene {
            bar: Rect { x: 0.0, y: 0.0, w, h: bar_h },
            keys: Rect { x: 0.0, y: bar_h, w, h: keys_h },
            trackpad: Rect { x: w * 0.18, y: bar_h + keys_h, w: if pad_mode { 0.0 } else { w * 0.64 }, h: rest - keys_h },
        }
    }

    pub fn bar_button(&self, i: usize) -> Rect {
        let w = self.bar.w / BAR.len() as f64;
        Rect { x: w * i as f64, y: self.bar.y, w, h: self.bar.h }
    }

    /// The rectangle of key `col` in row `row`, rows filling the keys area, widths in key units.
    pub fn key_rect(&self, row: usize, col: usize) -> Rect {
        let keys = ROWS[row];
        let units: f64 = keys.iter().map(|d| d.width).sum();
        let unit = self.keys.w / units;
        let h = self.keys.h / ROWS.len() as f64;
        let x = keys[..col].iter().map(|d| d.width).sum::<f64>() * unit;
        Rect { x, y: self.keys.y + h * row as f64, w: keys[col].width * unit, h }
    }

    /// A gamepad control as a circle: centre and radius.
    pub fn pad_circle(&self, i: usize) -> (f64, f64, f64) {
        let (_, _, fx, fy) = PAD[i];
        let r = self.keys.h.min(self.keys.w) * if i >= 10 { 0.06 } else { 0.095 };
        (self.keys.x + fx * self.keys.w, self.keys.y + fy * self.keys.h, r)
    }

    pub fn hit(&self, x: f64, y: f64, pad_mode: bool) -> Hit {
        if self.bar.contains(x, y) {
            let i = ((x / self.bar.w) * BAR.len() as f64) as usize;
            return Hit::Bar(BAR[i.min(BAR.len() - 1)].0);
        }
        if pad_mode {
            return self.hit_pad(x, y);
        }
        if self.trackpad.contains(x, y) {
            return Hit::Trackpad;
        }
        if self.keys.contains(x, y) {
            let row = (((y - self.keys.y) / self.keys.h) * ROWS.len() as f64) as usize;
            let row = row.min(ROWS.len() - 1);
            for col in 0..ROWS[row].len() {
                if self.key_rect(row, col).contains(x, y) {
                    return Hit::Key(row, col);
                }
            }
        }
        Hit::Nothing
    }

    fn hit_pad(&self, x: f64, y: f64) -> Hit {
        (0..PAD.len())
            .map(|i| { let (cx, cy, r) = self.pad_circle(i); (i, ((x - cx).powi(2) + (y - cy).powi(2)).sqrt() / r) })
            .filter(|(_, d)| *d <= 1.35)          // a little forgiving around each circle
            .min_by(|a, b| a.1.total_cmp(&b.1))
            .map(|(i, _)| Hit::Pad(PAD[i].0))
            .unwrap_or(if self.keys.contains(x, y) { Hit::Stick((x >= self.keys.x + self.keys.w / 2.0) as u8) }
                       else { Hit::Nothing })
    }
}
