//! The line-art symbols of the top bar and the gamepad's middle column (ported from Hingeboard 0.1's draw_icon):
//! light grey on black, centred in their box; the mouse buttons and padlock use the orange accent.
use gtk::cairo::Context;
use std::f64::consts::PI;

#[derive(Clone, Copy, PartialEq)]
pub enum Icon {
    MouseLeft,
    MouseRight,
    Mic,
    Pad,
    Keys,
    Phone,
    Select,
    Start,
    Swap,
    Flip,
    Screens,
    Computer,
    ComputerOn,
}

const FG: (f64, f64, f64) = (0.92, 0.93, 0.95);
const ORANGE: (f64, f64, f64) = (1.0, 0.55, 0.1);

fn rrect(cr: &Context, x: f64, y: f64, w: f64, h: f64, r: f64) {
    cr.new_sub_path();
    cr.arc(x + w - r, y + r, r, -PI / 2.0, 0.0);
    cr.arc(x + w - r, y + h - r, r, 0.0, PI / 2.0);
    cr.arc(x + r, y + h - r, r, PI / 2.0, PI);
    cr.arc(x + r, y + r, r, PI, 1.5 * PI);
    cr.close_path();
}

fn rgb(cr: &Context, c: (f64, f64, f64)) {
    cr.set_source_rgb(c.0, c.1, c.2);
}

pub fn draw(cr: &Context, x: f64, y: f64, w: f64, h: f64, what: Icon) {
    let s = w.min(h) * 0.62;
    let (cx, cy) = (x + w / 2.0, y + h / 2.0);
    let _ = cr.save();
    rgb(cr, FG);
    cr.set_line_width((s * 0.06).max(1.5));
    match what {
        Icon::MouseLeft | Icon::MouseRight => mouse(cr, cx, cy, s, what == Icon::MouseRight),
        Icon::Mic => mic(cr, cx, cy, s),
        Icon::Pad => pad(cr, cx, cy, s),
        Icon::Keys => keys(cr, cx, cy, s),
        Icon::Phone => phone(cr, cx, cy, s),
        Icon::Select => {
            let q = s * 0.42;
            rrect(cr, cx - q * 0.9, cy - q * 0.75, q * 1.2, q * 0.95, q * 0.15);
            let _ = cr.stroke();
            rrect(cr, cx - q * 0.3, cy - q * 0.2, q * 1.2, q * 0.95, q * 0.15);
            let _ = cr.stroke();
        }
        Icon::Swap => {
            // a keyboard (key dots) above a trackpad (blank), and an up/down arrow: the two panels trade jobs
            let q = s * 0.42;
            rrect(cr, cx - q * 1.05, cy - q * 0.95, q * 1.25, q * 0.75, q * 0.12); // the keyboard
            rrect(cr, cx - q * 1.05, cy + q * 0.2, q * 1.25, q * 0.75, q * 0.12); // the trackpad
            let _ = cr.stroke();
            for row in 0..2 {
                for col in 0..4 {
                    let (kx, ky) = (cx - q * 0.86 + col as f64 * q * 0.29, cy - q * 0.74 + row as f64 * q * 0.3);
                    cr.rectangle(kx, ky, q * 0.17, q * 0.14);
                }
            }
            let _ = cr.fill();
            let ax = cx + q * 0.62;
            cr.move_to(ax, cy - q * 0.85);
            cr.line_to(ax, cy + q * 0.85);
            cr.move_to(ax - q * 0.26, cy - q * 0.58);
            cr.line_to(ax, cy - q * 0.85);
            cr.line_to(ax + q * 0.26, cy - q * 0.58);
            cr.move_to(ax - q * 0.26, cy + q * 0.58);
            cr.line_to(ax, cy + q * 0.85);
            cr.line_to(ax + q * 0.26, cy + q * 0.58);
            let _ = cr.stroke();
        }
        Icon::Flip => {
            // a full turn-around arrow (three quarters of a circle, a big head): both panels upside down
            let q = s * 0.42;
            cr.arc(cx, cy, q, -0.35 * PI, 1.3 * PI);
            let _ = cr.stroke();
            let (ex, ey) = (cx + q * (-0.35 * PI).cos(), cy + q * (-0.35 * PI).sin());
            cr.move_to(ex - q * 0.5, ey - q * 0.05);
            cr.line_to(ex + q * 0.05, ey);
            cr.line_to(ex - q * 0.05, ey + q * 0.55);
            let _ = cr.stroke();
        }
        Icon::Screens => {
            // a monitor on its stand: mirror <-> TV only
            let q = s * 0.42;
            rrect(cr, cx - q, cy - q * 0.7, q * 2.0, q * 1.2, q * 0.1);
            cr.move_to(cx, cy + q * 0.5);
            cr.line_to(cx, cy + q * 0.8);
            cr.move_to(cx - q * 0.45, cy + q * 0.8);
            cr.line_to(cx + q * 0.45, cy + q * 0.8);
            let _ = cr.stroke();
        }
        Icon::Computer | Icon::ComputerOn => {
            // a laptop, its screen orange while the keys and the trackpad are the computer's
            let q = s * 0.42;
            rrect(cr, cx - q * 0.8, cy - q * 0.8, q * 1.6, q * 1.1, q * 0.1);
            let _ = cr.stroke();
            cr.move_to(cx - q * 1.2, cy + q * 0.65);
            cr.line_to(cx + q * 1.2, cy + q * 0.65);
            let _ = cr.stroke();
            if what == Icon::ComputerOn {
                rgb(cr, ORANGE);
                cr.rectangle(cx - q * 0.6, cy - q * 0.6, q * 1.2, q * 0.7);
                let _ = cr.fill();
            }
        }
        Icon::Start => {
            let q = s * 0.42;
            for dy in [-0.45, 0.0, 0.45] {
                cr.move_to(cx - q, cy + dy * q);
                cr.line_to(cx + q, cy + dy * q);
            }
            let _ = cr.stroke();
        }
    }
    let _ = cr.restore();
}

/// A mouse with the right (or left) button orange.
fn mouse(cr: &Context, cx: f64, cy: f64, s: f64, right: bool) {
    let (mw, mh) = (s * 0.75, s * 1.15);
    let (x0, y0) = (cx - mw / 2.0, cy - mh / 2.0);
    rrect(cr, x0, y0, mw, mh, mw * 0.45);
    let _ = cr.stroke();
    let _ = cr.save();
    rrect(cr, x0, y0, mw, mh, mw * 0.45);
    cr.clip();
    rgb(cr, ORANGE);
    cr.rectangle(if right { cx } else { x0 }, y0, mw / 2.0, mh * 0.42);
    let _ = cr.fill();
    let _ = cr.restore();
    cr.move_to(cx, y0);
    cr.line_to(cx, y0 + mh * 0.42);
    cr.move_to(x0, y0 + mh * 0.42);
    cr.line_to(x0 + mw, y0 + mh * 0.42);
    let _ = cr.stroke();
}

fn mic(cr: &Context, cx: f64, cy: f64, s: f64) {
    let (mw, mh) = (s * 0.42, s * 0.75);
    rrect(cr, cx - mw / 2.0, cy - s * 0.62, mw, mh, mw / 2.0);
    let _ = cr.fill();
    cr.arc(cx, cy - s * 0.12, s * 0.38, 0.1 * PI, 0.9 * PI);
    let _ = cr.stroke();
    cr.move_to(cx, cy + s * 0.26);
    cr.line_to(cx, cy + s * 0.45);
    cr.move_to(cx - s * 0.2, cy + s * 0.45);
    cr.line_to(cx + s * 0.2, cy + s * 0.45);
    let _ = cr.stroke();
}

fn pad(cr: &Context, cx: f64, cy: f64, s: f64) {
    let (bw, bh) = (s * 1.7, s * 0.95);
    rrect(cr, cx - bw / 2.0, cy - bh / 2.0, bw, bh, bh * 0.45);
    let _ = cr.stroke();
    let (dx, d) = (cx - bw * 0.25, s * 0.13);
    cr.rectangle(dx - d * 1.5, cy - d / 2.0, d * 3.0, d);
    cr.rectangle(dx - d / 2.0, cy - d * 1.5, d, d * 3.0);
    let _ = cr.fill();
    let (bx, r) = (cx + bw * 0.25, s * 0.07);
    for (ox, oy) in [(0.0, -2.2), (2.2, 0.0), (0.0, 2.2), (-2.2, 0.0)] {
        cr.new_sub_path();
        cr.arc(bx + ox * r, cy + oy * r, r, 0.0, 2.0 * PI);
        let _ = cr.fill();
    }
}

fn keys(cr: &Context, cx: f64, cy: f64, s: f64) {
    let (bw, bh) = (s * 1.8, s * 0.9);
    rrect(cr, cx - bw / 2.0, cy - bh / 2.0, bw, bh, s * 0.1);
    let _ = cr.stroke();
    let (kw, kh) = (bw / 10.5, bh / 5.5);
    for row in 0..3 {
        for col in 0..8 {
            cr.rectangle(
                cx - bw / 2.0 + kw * (0.9 + col as f64 * 1.15),
                cy - bh / 2.0 + kh * (0.8 + row as f64 * 1.2),
                kw * 0.8,
                kh * 0.75,
            );
        }
    }
    cr.rectangle(cx - bw * 0.25, cy - bh / 2.0 + kh * 4.4, bw * 0.5, kh * 0.6);
    let _ = cr.fill();
}

/// Back to the phone GUI: a smartphone (body, screen, home bar).
fn phone(cr: &Context, cx: f64, cy: f64, s: f64) {
    let (pw, ph) = (s * 0.62, s * 1.15);
    let (x0, y0) = (cx - pw / 2.0, cy - ph / 2.0);
    rrect(cr, x0, y0, pw, ph, pw * 0.18);
    let _ = cr.stroke();
    cr.rectangle(x0 + pw * 0.14, y0 + ph * 0.12, pw * 0.72, ph * 0.66);
    let _ = cr.stroke();
    cr.move_to(cx - pw * 0.15, y0 + ph * 0.89);
    cr.line_to(cx + pw * 0.15, y0 + ph * 0.89);
    let _ = cr.stroke();
}
