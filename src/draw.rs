//! Drawing the panel with cairo: dark keys, bright letters, latched modifiers in the accent colour, the trackpad as
//! a quiet outline, the gamepad as Xbox-coloured circles, and the altbryson.com splash on launch.
use crate::keys::KeyState;
use crate::layout::{is_letter, label, ROWS};
use crate::scene::{PadCtl, Rect, Scene, BAR, PAD};
use gtk::cairo::Context;

const ACCENT: (f64, f64, f64) = (0.21, 0.52, 0.89);
const KEY: (f64, f64, f64) = (0.17, 0.17, 0.19);
const GAP: f64 = 3.5;

fn rrect(cr: &Context, r: Rect, rad: f64) {
    let (x, y, w, h) = (r.x + GAP, r.y + GAP, r.w - 2.0 * GAP, r.h - 2.0 * GAP);
    let rad = rad.min(w / 2.0).min(h / 2.0);
    cr.new_sub_path();
    cr.arc(x + w - rad, y + rad, rad, -std::f64::consts::FRAC_PI_2, 0.0);
    cr.arc(x + w - rad, y + h - rad, rad, 0.0, std::f64::consts::FRAC_PI_2);
    cr.arc(x + rad, y + h - rad, rad, std::f64::consts::FRAC_PI_2, std::f64::consts::PI);
    cr.arc(x + rad, y + rad, rad, std::f64::consts::PI, 1.5 * std::f64::consts::PI);
    cr.close_path();
}

/// Centred text on one baseline per size (so q, y and p sit level with a), shrunk to fit max_w.
fn text_fit(cr: &Context, s: &str, cx: f64, cy: f64, size: f64, max_w: f64, rgb: (f64, f64, f64), a: f64) {
    cr.set_font_size(size);
    let size = match cr.text_extents(s) {
        Ok(e) if e.x_advance() > max_w && e.x_advance() > 0.0 => size * max_w / e.x_advance(),
        _ => size,
    };
    cr.set_font_size(size);
    cr.set_source_rgba(rgb.0, rgb.1, rgb.2, a);
    if let (Ok(e), Ok(f)) = (cr.text_extents(s), cr.font_extents()) {
        cr.move_to(cx - e.x_advance() / 2.0, cy + (f.ascent() - f.descent()) / 2.0);
        let _ = cr.show_text(s);
    }
}

fn text(cr: &Context, s: &str, cx: f64, cy: f64, size: f64, rgb: (f64, f64, f64)) {
    text_fit(cr, s, cx, cy, size, f64::INFINITY, rgb, 1.0);
}

fn fill(cr: &Context, rgb: (f64, f64, f64)) {
    cr.set_source_rgb(rgb.0, rgb.1, rgb.2);
    let _ = cr.fill();
}

pub fn bar(cr: &Context, sc: &Scene, pad_mode: bool) {
    for (i, (b, name)) in BAR.iter().enumerate() {
        let r = sc.bar_button(i);
        rrect(cr, r, 12.0);
        let on = pad_mode && matches!(b, crate::scene::Bar::Mode);
        fill(cr, if on { ACCENT } else { (0.12, 0.12, 0.14) });
        text(cr, name, r.x + r.w / 2.0, r.y + r.h / 2.0, r.h * 0.34, (0.85, 0.85, 0.88));
    }
}

pub fn keyboard(cr: &Context, sc: &Scene, st: &KeyState, pressed: &[(usize, usize)]) {
    for (row, keys) in ROWS.iter().enumerate() {
        for (col, def) in keys.iter().enumerate() {
            let r = sc.key_rect(row, col);
            rrect(cr, r, 9.0);
            let lit = st.is_latched(def.code) || (def.code == evdev::Key::KEY_CAPSLOCK && st.caps);
            let down = pressed.contains(&(row, col));
            fill(cr, if lit { ACCENT } else if down { (0.32, 0.32, 0.36) } else { KEY });
            let fg = if is_letter(def) { (0.97, 0.97, 0.98) } else { (0.72, 0.72, 0.76) };
            text_fit(cr, &label(def, st.shift(), st.caps), r.x + r.w / 2.0, r.y + r.h / 2.0, r.h * 0.36, r.w * 0.8, fg, 1.0);
        }
    }
    let t = sc.trackpad;
    if t.w > 0.0 {
        rrect(cr, t, 18.0);
        cr.set_source_rgb(0.10, 0.10, 0.12);
        let _ = cr.fill_preserve();
        cr.set_source_rgb(0.24, 0.24, 0.27);
        cr.set_line_width(1.5);
        let _ = cr.stroke();
    }
}

/// sticks: each active thumbstick as (where the thumb landed, where it is now).
pub fn gamepad(cr: &Context, sc: &Scene, held: &[PadCtl], sticks: &[((f64, f64), (f64, f64))]) {
    for (i, (ctl, name, _, _)) in PAD.iter().enumerate() {
        let (cx, cy, r) = sc.pad_circle(i);
        cr.new_sub_path();
        cr.arc(cx, cy, r, 0.0, 2.0 * std::f64::consts::PI);
        let base = match name.as_ref() {
            "A" => (0.30, 0.68, 0.30), "B" => (0.82, 0.26, 0.24), "X" => (0.22, 0.48, 0.86),
            "Y" => (0.90, 0.72, 0.15), _ => (0.26, 0.26, 0.30),
        };
        let k = if held.contains(ctl) { 1.35 } else { 1.0 };
        fill(cr, (base.0 * k, base.1 * k, base.2 * k));
        text(cr, name, cx, cy, r * if name.len() > 1 { 0.42 } else { 0.8 }, (0.97, 0.97, 0.98));
    }
    let r = sc.stick_radius();
    for &((sx, sy), (x, y)) in sticks {
        cr.new_sub_path();
        cr.arc(sx, sy, r, 0.0, 2.0 * std::f64::consts::PI);
        cr.set_source_rgba(1.0, 1.0, 1.0, 0.10);
        let _ = cr.fill();
        let (dx, dy) = (x - sx, y - sy);
        let k = (dx.hypot(dy) / r).max(1.0);
        cr.new_sub_path();
        cr.arc(sx + dx / k, sy + dy / k, r * 0.42, 0.0, 2.0 * std::f64::consts::PI);
        fill(cr, (0.55, 0.55, 0.60));
    }
}

/// The launch splash (Bryson's rule: app name + altbryson.com for a few seconds). `alpha` fades it out.
pub fn splash(cr: &Context, w: f64, h: f64, alpha: f64) {
    cr.set_source_rgba(0.0, 0.0, 0.0, 0.85 * alpha);
    cr.rectangle(0.0, 0.0, w, h);
    let _ = cr.fill();
    let a = alpha.clamp(0.0, 1.0);
    text_fit(cr, "Hingeboard", w / 2.0, h * 0.45, h * 0.09, w, (1.0, 1.0, 1.0), a);
    text_fit(cr, "altbryson.com", w / 2.0, h * 0.58, h * 0.045, w, (1.0, 1.0, 1.0), a * 0.7);
}

