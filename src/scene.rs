//! Where everything sits, in the laptop frame (hinge at the top), as in Hingeboard 0.1: a dead strip along the hinge
//! (TOP_PAD), the icon row reaching halfway into it, the keys filling the rest; the gamepad uses fingertip-sized
//! circles (FINGER_MM, from the panel's real size) and floating thumbsticks in the lower halves.
use crate::layout::ROWS;
use evdev::Key;

pub const TOP_PAD: f64 = 0.14; // "squeeze the keyboard a bit more from the top"
pub const FINGER_MM: f64 = 11.0; // a direction / face button's diameter
pub const STICK_R: f64 = 0.17; // a thumbstick's travel, a fraction of the pad area's height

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
    Mic,
    Toggle,
    Swap,
    Flip,
    Screens,
    /// the phone is the computer's keyboard and trackpad (peripheral), or its own (owner)
    Peripheral,
    Exit,
}

/// The icon row, as 0.1 had it: in the laptop desktop session also swap (keyboard <-> desktop screen) and flip (both
/// upside down), and screens (mirror <-> TV only) while an external display is connected; Exit always last.
pub fn bar_items() -> Vec<Bar> {
    if trackpad_role() {
        return vec![]; // the whole panel tracks; right click pops up beside the finger (app.rs)
    }
    // the keyboard keeps its click buttons; only the trackpad panel has none (Bryson 2026-12-18)
    let mut v = vec![Bar::LeftClick, Bar::RightClick, Bar::Mic, Bar::Toggle];
    if crate::usbhid::dir().is_some() {
        v.push(Bar::Peripheral); // lit; a tap is the way back, so no second exit button
        return v;
    }
    if crate::usbhid::computer_there() {
        v.push(Bar::Peripheral);
    }
    // swap and flip only with a monitor: unplugged the keyboard always sits below the desktop (Bryson 2026-12-18)
    if crate::openduo::in_desktop_session() && crate::openduo::external_connected() {
        v.extend([Bar::Swap, Bar::Flip, Bar::Screens]);
    }
    v.push(Bar::Exit);
    v
}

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
    Stick(u8),
    Trackpad,
    Nothing,
}

/// A gamepad control: what it sends, its label, and its circle (centre, radius) or square (middle column).
pub struct PadItem {
    pub ctl: Hit,
    pub label: &'static str,
    pub cx: f64,
    pub cy: f64,
    pub r: f64,
    pub square: bool,
}

/// This window is the trackpad panel (HINGEBOARD_ROLE=trackpad from hingeboard-session, monitor mode): an outlined
/// tracking area plus a row of buttons along the hinge, instead of the keyboard.
pub fn trackpad_role() -> bool {
    std::env::var("HINGEBOARD_ROLE").map(|v| v == "trackpad").unwrap_or(false)
}

/// The layout is flipped (HINGEBOARD_FLIP=1 from hingeboard-session): the hinge is at the bottom of the drawing.
fn flipped() -> bool {
    std::env::var("HINGEBOARD_FLIP").map(|v| v == "1").unwrap_or(false)
}

pub struct Scene {
    pub w: f64,
    pub h: f64,
    pub pad_mode: bool,
    top: f64,
    bar_h: f64,
    keys_y: f64,
    /// the bottom of the key rows (the panel's far edge, or the bar when the bar is at the bottom)
    keys_end: f64,
    /// where the icon row starts (top, or bottom when flipped: always next to the hinge)
    bar_y: f64,
    px_per_mm: f64,
    pub bar: Vec<Bar>,
    /// the trackpad role's tracking area (outlined); None for the keyboard
    pub pad_area: Option<Rect>,
}

impl Scene {
    pub fn new(w: f64, h: f64, pad_mode: bool, px_per_mm: f64) -> Self {
        let top = h * if pad_mode { 0.03 } else { TOP_PAD };
        let inner = h - top;
        let bar_h = if pad_mode { 0.0 } else { inner * 0.11 };
        let bar = bar_items();
        // Flipped (hingeboard-session layout flip): the hinge is at the bottom of what we draw, so the icon row and the
        // dead strip move there, next to the hinge (Bryson 2026-12-18: "the button should be near the hinge").
        let mut sc = if flipped() && !pad_mode {
            let gap = inner * 0.02;
            Scene {
                w,
                h,
                pad_mode,
                top,
                bar_h,
                keys_y: gap,
                keys_end: h - top - bar_h - gap,
                bar_y: h - top * 0.5 - bar_h + 3.0,
                px_per_mm,
                bar,
                pad_area: None,
            }
        } else {
            Scene {
                w,
                h,
                pad_mode,
                top,
                bar_h,
                keys_y: top + bar_h + inner * 0.02,
                keys_end: h,
                bar_y: top * 0.5 + 3.0,
                px_per_mm,
                bar,
                pad_area: None,
            }
        };
        if trackpad_role() && !pad_mode {
            sc.pad_area = Some(Rect { x: 0.0, y: 0.0, w, h }); // all of it (Bryson: no buttons, no outline)
        }
        sc
    }

    fn mm(&self, mm: f64) -> f64 {
        mm * self.px_per_mm
    }

    /// The icon row reaches halfway into the dead strip ("scooch up the special buttons").
    pub fn bar_button(&self, i: usize) -> Rect {
        let bw = self.w / self.bar.len() as f64;
        Rect { x: bw * i as f64 + 3.0, y: self.bar_y, w: bw - 6.0, h: self.bar_h - 6.0 }
    }

    pub fn key_rect(&self, row: usize, col: usize) -> Rect {
        let keys = ROWS[row];
        let unit = self.w / keys.iter().map(|d| d.width).sum::<f64>();
        let rh = (self.keys_end - self.keys_y) / ROWS.len() as f64;
        let x = keys[..col].iter().map(|d| d.width).sum::<f64>() * unit;
        Rect { x, y: self.keys_y + rh * row as f64, w: keys[col].width * unit, h: rh }
    }

    pub fn stick_radius(&self) -> f64 {
        (self.h - self.top) * STICK_R
    }

    /// Where the thumbstick zones start (below the D-pad and X Y A B).
    pub fn stick_zone_y(&self) -> f64 {
        let rb = self.mm(FINGER_MM) / 2.0;
        self.top + 0.36 * (self.h - self.top) + 2.0 * rb * 1.12 + rb + 0.03 * (self.h - self.top)
    }

    pub fn pad_items(&self) -> Vec<PadItem> {
        let ph = self.h - self.top;
        let rb = self.mm(FINGER_MM) / 2.0;
        let arm = 2.0 * rb * 1.12;
        let (dcx, fcx, fcy) = (0.20 * self.w, 0.80 * self.w, self.top + 0.36 * ph);
        let mut v = Vec::new();
        let mut add = |ctl, label, cx, cy, r, square| v.push(PadItem { ctl, label, cx, cy, r, square });
        for (k, l, hx, hy) in [
            (Key::KEY_UP, "\u{25b2}", 0.0, -1.0),
            (Key::KEY_DOWN, "\u{25bc}", 0.0, 1.0),
            (Key::KEY_LEFT, "\u{25c0}", -1.0, 0.0),
            (Key::KEY_RIGHT, "\u{25b6}", 1.0, 0.0),
        ] {
            add(Hit::Pad(PadCtl::Arrow(k)), l, dcx + hx * arm, fcy + hy * arm, rb, false);
        }
        for (k, l, ox, oy) in [
            (Key::BTN_WEST, "Y", 0.0, -1.0), // an Xbox pad sends X as NORTH and Y as WEST (the kernel's xpad)
            (Key::BTN_SOUTH, "A", 0.0, 1.0),
            (Key::BTN_NORTH, "X", -1.0, 0.0),
            (Key::BTN_EAST, "B", 1.0, 0.0),
        ] {
            add(Hit::Pad(PadCtl::Button(k)), l, fcx + ox * arm, fcy + oy * arm, rb, false);
        }
        let lr = 0.055 * self.w.min(ph);
        add(
            Hit::Pad(PadCtl::Button(Key::BTN_TL)),
            "L",
            0.05 * self.w + lr * 0.4,
            self.top + 0.08 * ph + lr * 0.4,
            lr,
            false,
        );
        add(
            Hit::Pad(PadCtl::Button(Key::BTN_TR)),
            "R",
            0.95 * self.w - lr * 0.4,
            self.top + 0.08 * ph + lr * 0.4,
            lr,
            false,
        );
        // the middle column: back to the keyboard, Select, Start
        let bs = self.mm(FINGER_MM) * 0.7;
        for (i, (ctl, l)) in [
            (Hit::Bar(Bar::Toggle), "keys"),
            (Hit::Pad(PadCtl::Button(Key::BTN_SELECT)), "select"),
            (Hit::Pad(PadCtl::Button(Key::BTN_START)), "start"),
        ]
        .into_iter()
        .enumerate()
        {
            add(ctl, l, self.w / 2.0, self.top + 0.02 * ph + bs / 2.0 + i as f64 * bs * 1.45, bs / 2.0, true);
        }
        v
    }

    pub fn hit(&self, x: f64, y: f64) -> Hit {
        if self.pad_mode {
            for it in self.pad_items() {
                let inside = if it.square {
                    (x - it.cx).abs() <= it.r && (y - it.cy).abs() <= it.r
                } else {
                    (x - it.cx).hypot(y - it.cy) <= it.r * 1.15
                };
                if inside {
                    return it.ctl;
                }
            }
            return if y >= self.stick_zone_y() { Hit::Stick((x >= self.w / 2.0) as u8) } else { Hit::Nothing };
        }
        for (i, b) in self.bar.iter().enumerate() {
            if self.bar_button(i).contains(x, y) {
                return Hit::Bar(*b);
            }
        }
        if let Some(r) = &self.pad_area {
            return if r.contains(x, y) { Hit::Trackpad } else { Hit::Nothing };
        }
        if y >= self.keys_y && y < self.keys_end {
            let row = (((y - self.keys_y) / (self.keys_end - self.keys_y)) * ROWS.len() as f64) as usize;
            let row = row.min(ROWS.len() - 1);
            for col in 0..ROWS[row].len() {
                if self.key_rect(row, col).contains(x, y) {
                    return Hit::Key(row, col);
                }
            }
        }
        Hit::Nothing // the dead strip along the hinge
    }
}
