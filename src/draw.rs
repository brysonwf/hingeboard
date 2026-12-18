//! Drawing, as Hingeboard 0.1: TRUE black (the AMOLED pixels stay off), keys as outlines filled only while pressed,
//! non-letter keys a little dimmer, latched modifiers outlined blue, the top bar as icons only, the gamepad as
//! fingertip circles outlined in the Xbox colours; and the altbryson.com splash on launch.
use crate::icons::{self, Icon};
use crate::keys::KeyState;
use crate::layout::{is_letter, label, ROWS};
use crate::scene::{Bar, Hit, PadCtl, Scene};
use evdev::Key;
use gtk::cairo::Context;
use std::f64::consts::PI;

const BLUE: (f64, f64, f64) = (0.25, 0.55, 0.95);
const EDGE: (f64, f64, f64) = (0.38, 0.40, 0.46);
const EDGE_DIM: (f64, f64, f64) = (0.26, 0.27, 0.31);
const PRESS_GREY: (f64, f64, f64) = (0.16, 0.17, 0.20);
const FG: (f64, f64, f64) = (0.92, 0.93, 0.95);
const GAP: f64 = 3.5;

fn rgb(cr: &Context, c: (f64, f64, f64)) {
    cr.set_source_rgb(c.0, c.1, c.2);
}

fn rrect(cr: &Context, x: f64, y: f64, w: f64, h: f64, r: f64) {
    let r = r.min(w / 2.0).min(h / 2.0).max(0.0);
    cr.new_sub_path();
    cr.arc(x + w - r, y + r, r, -PI / 2.0, 0.0);
    cr.arc(x + w - r, y + h - r, r, 0.0, PI / 2.0);
    cr.arc(x + r, y + h - r, r, PI / 2.0, PI);
    cr.arc(x + r, y + r, r, PI, 1.5 * PI);
    cr.close_path();
}

/// Centred text, shrunk to fit max_w, on one baseline per size.
fn text(cr: &Context, s: &str, cx: f64, cy: f64, size: f64, max_w: f64, c: (f64, f64, f64), a: f64) {
    cr.set_font_size(size);
    let size = match cr.text_extents(s) {
        Ok(e) if e.x_advance() > max_w && e.x_advance() > 0.0 => size * max_w / e.x_advance(),
        _ => size,
    };
    cr.set_font_size(size);
    cr.set_source_rgba(c.0, c.1, c.2, a);
    if let (Ok(e), Ok(f)) = (cr.text_extents(s), cr.font_extents()) {
        cr.move_to(cx - e.x_advance() / 2.0, cy + (f.ascent() - f.descent()) / 2.0);
        let _ = cr.show_text(s);
    }
}

pub fn bar(cr: &Context, sc: &Scene, pressed: &[Hit]) {
    for (i, b) in sc.bar.iter().enumerate() {
        let r = sc.bar_button(i);
        if pressed.contains(&Hit::Bar(*b)) {
            rrect(cr, r.x, r.y, r.w, r.h, 8.0);
            rgb(cr, PRESS_GREY);
            let _ = cr.fill();
        }
        let icon = match b {
            Bar::LeftClick => Icon::MouseLeft,
            Bar::RightClick => Icon::MouseRight,
            Bar::Mic => Icon::Mic,
            Bar::Toggle => Icon::Pad,                // the mode a tap goes TO
            Bar::Swap => Icon::Swap,
            Bar::Flip => Icon::Flip,
            Bar::Screens => Icon::Screens,
            Bar::Exit => Icon::Phone,
        };
        icons::draw(cr, r.x, r.y, r.w, r.h, icon);
    }
}

pub fn keyboard(cr: &Context, sc: &Scene, st: &KeyState, pressed: &[Hit]) {
    for (row, keys) in ROWS.iter().enumerate() {
        for (col, def) in keys.iter().enumerate() {
            let c = sc.key_rect(row, col);
            let (x, y, w, h) = (c.x + GAP, c.y + GAP, c.w - 2.0 * GAP, c.h - 2.0 * GAP);
            let on = st.is_latched(def.code) || (def.code == Key::KEY_CAPSLOCK && st.caps);
            let edge = if on { BLUE } else if is_letter(def) { EDGE } else { EDGE_DIM };
            let r = 8.0f64.min(w / 4.0).min(h / 4.0);
            if pressed.contains(&Hit::Key(row, col)) {
                rrect(cr, x + 0.75, y + 0.75, w - 1.5, h - 1.5, r);
                rgb(cr, BLUE);
                let _ = cr.fill();
            }
            rrect(cr, x + 0.75, y + 0.75, w - 1.5, h - 1.5, r);
            rgb(cr, edge);
            cr.set_line_width(1.5);
            let _ = cr.stroke();
            text(cr, &label(def, st.shift(), st.caps), x + w / 2.0, y + h / 2.0, h * 0.38, w * 0.8, FG, 1.0);
        }
    }
}

fn pad_colour(label: &str) -> Option<(f64, f64, f64)> {
    match label {
        "A" => Some((0.30, 0.68, 0.30)),
        "B" => Some((0.82, 0.26, 0.24)),
        "X" => Some((0.22, 0.48, 0.86)),
        "Y" => Some((0.90, 0.72, 0.15)),
        _ => None,
    }
}

/// sticks: each active thumbstick as (where the thumb landed, where it is now).
pub fn gamepad(cr: &Context, sc: &Scene, pressed: &[Hit], sticks: &[((f64, f64), (f64, f64))]) {
    let zy = sc.stick_zone_y();                         // a dashed line where the two stick halves meet
    let _ = cr.save();
    rgb(cr, (0.30, 0.31, 0.36));
    cr.set_line_width(1.5);
    cr.set_dash(&[6.0, 8.0], 0.0);
    cr.move_to(sc.w / 2.0, zy + (sc.h - zy) * 0.15);
    cr.line_to(sc.w / 2.0, zy + (sc.h - zy) * 0.85);
    let _ = cr.stroke();
    let _ = cr.restore();
    for it in sc.pad_items() {
        let down = pressed.contains(&it.ctl);
        if it.square {
            if down {
                rrect(cr, it.cx - it.r, it.cy - it.r, 2.0 * it.r, 2.0 * it.r, 8.0);
                rgb(cr, PRESS_GREY);
                let _ = cr.fill();
            }
            let icon = match it.label { "keys" => Icon::Keys, "select" => Icon::Select, _ => Icon::Start };
            icons::draw(cr, it.cx - it.r, it.cy - it.r, 2.0 * it.r, 2.0 * it.r, icon);
            continue;
        }
        let colour = pad_colour(it.label);
        cr.new_sub_path();
        cr.arc(it.cx, it.cy, it.r - 1.0, 0.0, 2.0 * PI);
        if down {
            rgb(cr, colour.unwrap_or(BLUE));
            let _ = cr.fill_preserve();
        }
        rgb(cr, colour.unwrap_or(EDGE));
        cr.set_line_width(1.5);
        let _ = cr.stroke();
        let arrow = matches!(it.ctl, Hit::Pad(PadCtl::Arrow(_)));
        text(cr, it.label, it.cx, it.cy, it.r * if arrow { 0.7 } else { 0.9 }, it.r * 1.6, FG, 1.0);
    }
    let r = sc.stick_radius();
    for &((sx, sy), (x, y)) in sticks {
        cr.new_sub_path();
        cr.arc(sx, sy, r, 0.0, 2.0 * PI);
        rgb(cr, (0.30, 0.31, 0.36));
        cr.set_line_width(1.5);
        let _ = cr.stroke();
        let (dx, dy) = (x - sx, y - sy);
        let k = (dx.hypot(dy) / r).max(1.0);
        cr.new_sub_path();
        cr.arc(sx + dx / k, sy + dy / k, r * 0.42, 0.0, 2.0 * PI);
        rgb(cr, (0.55, 0.57, 0.65));
        let _ = cr.fill();
    }
}

/// The launch splash (Bryson's rule: app name + altbryson.com for a few seconds). alpha fades it out.
pub fn splash(cr: &Context, w: f64, h: f64, alpha: f64) {
    cr.set_source_rgba(0.0, 0.0, 0.0, 0.85 * alpha);
    cr.rectangle(0.0, 0.0, w, h);
    let _ = cr.fill();
    let a = alpha.clamp(0.0, 1.0);
    text(cr, "Hingeboard", w / 2.0, h * 0.45, h * 0.09, w, (1.0, 1.0, 1.0), a);
    text(cr, "altbryson.com", w / 2.0, h * 0.58, h * 0.045, w, (1.0, 1.0, 1.0), a * 0.7);
}

/// The right-click button that pops up beside a finger on the trackpad (like the gamepad's thumbstick does).
pub fn right_click(cr: &Context, (x, y): (f64, f64), r: f64, lit: bool) {
    cr.arc(x, y, r, 0.0, std::f64::consts::TAU);
    if lit { cr.set_source_rgb(0.30, 0.45, 0.75) } else { cr.set_source_rgb(0.16, 0.17, 0.19) }
    let _ = cr.fill_preserve();
    cr.set_source_rgb(0.45, 0.47, 0.50);
    cr.set_line_width(2.0);
    let _ = cr.stroke();
    text(cr, "Right", x, y, r * 0.42, r * 2.0, (1.0, 1.0, 1.0), 1.0);
}
