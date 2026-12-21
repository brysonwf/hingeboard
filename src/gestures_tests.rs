//! Tests of the trackpad gestures (gestures.rs): taps, drags, pointer moves, scrolling, glide, zoom.
use super::*;

fn engine() -> Engine {
    Engine::new(Config::default())
}

/// Moves finger `id` from (x, y) by (dx, dy) mm in `n` steps of 10 ms starting at time `t`; returns every output.
fn slide(e: &mut Engine, id: usize, (x, y): (f64, f64), (dx, dy): (f64, f64), n: usize, t: f64) -> Vec<Out> {
    (1..=n)
        .flat_map(|i| e.moved(id, x + dx * i as f64 / n as f64, y + dy * i as f64 / n as f64, t + 0.01 * i as f64))
        .collect()
}

#[test]
fn taps_click_by_finger_count() {
    let mut e = engine();
    e.down(0, 10.0, 10.0, 0.0);
    assert_eq!(e.up(0, 0.1), vec![Out::Click(Btn::Left)]);

    let mut e = engine();
    e.down(0, 10.0, 10.0, 0.0);
    e.down(1, 30.0, 10.0, 0.02);
    e.up(0, 0.1);
    assert_eq!(e.up(1, 0.11), vec![Out::Click(Btn::Right)]);

    let mut e = engine();
    for (i, x) in [10.0, 25.0, 40.0].into_iter().enumerate() {
        e.down(i, x, 10.0, 0.01 * i as f64);
    }
    e.up(0, 0.1);
    e.up(1, 0.1);
    assert_eq!(e.up(2, 0.12), vec![Out::Click(Btn::Middle)]);
}

#[test]
fn a_long_touch_or_a_move_is_no_tap() {
    let mut e = engine();
    e.down(0, 10.0, 10.0, 0.0);
    assert!(e.up(0, 0.6).is_empty());

    let mut e = engine();
    e.down(0, 10.0, 10.0, 0.0);
    let out = slide(&mut e, 0, (10.0, 10.0), (20.0, 0.0), 10, 0.0);
    assert!(out.iter().all(|o| matches!(o, Out::Move(_, 0))));
    let right: i32 = out.iter().map(|o| if let Out::Move(x, _) = o { *x } else { 0 }).sum();
    assert!(right > 140, "20 mm moved only {right} px");
    assert!(e.up(0, 0.12).is_empty());
}

#[test]
fn faster_moves_go_further() {
    let dist = |steps: usize| {
        let mut e = engine();
        e.down(0, 0.0, 0.0, 0.0);
        slide(&mut e, 0, (0.0, 0.0), (30.0, 0.0), steps, 0.0)
            .iter()
            .map(|o| if let Out::Move(x, _) = o { *x } else { 0 })
            .sum::<i32>()
    };
    assert!(dist(5) > dist(60) * 2, "fast {} slow {}", dist(5), dist(60));
}

#[test]
fn tap_then_touch_and_move_drags() {
    let mut e = engine();
    e.down(0, 10.0, 10.0, 0.0);
    e.up(0, 0.08);
    e.down(1, 10.0, 10.0, 0.2);
    let out = slide(&mut e, 1, (10.0, 10.0), (15.0, 5.0), 10, 0.2);
    assert_eq!(out.first(), Some(&Out::Button(Btn::Left, true)));
    assert_eq!(e.up(1, 0.5), vec![Out::Button(Btn::Left, false)]);
    // too late after the tap: just a pointer move
    e.down(2, 10.0, 10.0, 0.6);
    e.up(2, 0.65);
    e.down(3, 10.0, 10.0, 1.5);
    assert!(!slide(&mut e, 3, (10.0, 10.0), (15.0, 0.0), 5, 1.5).contains(&Out::Button(Btn::Left, true)));
}

#[test]
fn two_fingers_scroll_the_content_their_way_then_glide() {
    let mut e = engine();
    e.down(0, 20.0, 40.0, 0.0);
    e.down(1, 40.0, 40.0, 0.0);
    // both fingers up the panel by 20 mm: the content follows = the view scrolls down (wheel negative)
    let mut v = 0.0;
    for i in 1..=10 {
        let y = 40.0 - 2.0 * i as f64;
        let t = 0.01 * i as f64;
        for o in e.moved(0, 20.0, y, t).into_iter().chain(e.moved(1, 40.0, y, t)) {
            if let Out::Scroll(_, dy) = o {
                v += dy;
            }
        }
    }
    assert!(v < -200.0, "scrolled {v}");
    e.up(0, 0.11);
    assert!(e.up(1, 0.11).is_empty(), "no click after a scroll");
    let glide: f64 = (1..30)
        .flat_map(|i| e.tick(0.11 + 0.016 * i as f64))
        .map(|o| match o {
            Out::Scroll(_, dy) => dy,
            _ => 0.0,
        })
        .sum();
    assert!(glide < 0.0, "the glide goes on the same way: {glide}");
    assert!(e.tick(5.0).is_empty(), "and stops");
}

#[test]
fn fingers_apart_zoom_in_together_zoom_out() {
    let zoom = |to: f64| {
        let mut e = engine();
        e.down(0, 30.0, 40.0, 0.0);
        e.down(1, 50.0, 40.0, 0.0);
        let mut z = 0;
        for i in 1..=10 {
            let half = 10.0 + (to - 10.0) * i as f64 / 10.0;
            let t = 0.01 * i as f64;
            for o in e.moved(0, 40.0 - half, 40.0, t).into_iter().chain(e.moved(1, 40.0 + half, 40.0, t)) {
                if let Out::Zoom(n) = o {
                    z += n;
                }
            }
        }
        z
    };
    assert!(zoom(25.0) >= 2, "apart: {}", zoom(25.0));
    assert!(zoom(2.0) <= -1, "together: {}", zoom(2.0));
}

#[test]
fn the_last_finger_of_a_scroll_does_not_move_the_pointer() {
    let mut e = engine();
    e.down(0, 20.0, 40.0, 0.0);
    e.down(1, 40.0, 40.0, 0.0);
    e.up(1, 0.1);
    assert!(slide(&mut e, 0, (20.0, 40.0), (10.0, 0.0), 5, 0.1).is_empty());
}

#[test]
fn a_resting_thumb_is_ignored() {
    let mut e = engine();
    e.down(0, 20.0, 100.0, 0.0); // the thumb, still
    e.down(1, 40.0, 40.0, 0.0);
    let out = slide(&mut e, 1, (40.0, 40.0), (20.0, 0.0), 10, 0.0);
    let right: i32 = out.iter().map(|o| if let Out::Move(x, _) = o { *x } else { 0 }).sum();
    assert!(right > 60, "the moving finger points: {right} px");
    assert!(!out.iter().any(|o| matches!(o, Out::Scroll(..) | Out::Zoom(_))));
}

#[test]
fn three_fingers_drag_only_when_switched_on() {
    let run = |on: bool| {
        let mut e = Engine::new(Config { three_finger_drag: on, ..Config::default() });
        for (i, x) in [20.0, 35.0, 50.0].into_iter().enumerate() {
            e.down(i, x, 40.0, 0.0);
        }
        let mut out = Vec::new();
        for s in 1..=10 {
            for i in 0..3 {
                let x = 20.0 + 15.0 * i as f64 + 2.0 * s as f64;
                out.extend(e.moved(i, x, 40.0, 0.01 * s as f64));
            }
        }
        for i in 0..3 {
            out.extend(e.up(i, 0.2));
        }
        out
    };
    let on = run(true);
    assert_eq!(on.first(), Some(&Out::Button(Btn::Left, true)));
    assert_eq!(on.last(), Some(&Out::Button(Btn::Left, false)));
    assert!(on.iter().any(|o| matches!(o, Out::Move(x, _) if *x > 0)));
    assert!(run(false).is_empty(), "off: three moving fingers do nothing");
}

#[test]
fn the_pointer_curve_is_precise_slow_and_far_fast() {
    let c = Config::default();
    assert!(c.pointer_gain(5.0) < c.px_per_mm * 0.6, "slow is fine-grained");
    assert!(c.pointer_gain(500.0) > c.px_per_mm * 3.0, "fast goes far");
    let mut last = 0.0;
    for v in (0..60).map(|i| i as f64 * 10.0) {
        let g = c.pointer_gain(v);
        assert!(g >= last, "the gain never drops as the finger speeds up");
        last = g;
    }
    assert!(c.scroll_gain(800.0) > c.scroll_gain(10.0) * 2.0, "a flick scrolls further");
}

#[test]
fn the_owners_settings_file() {
    let c = Config::with_file("speed = 2\nnatural = off  # like a mouse wheel\nthree_finger_drag = on\nbogus = 7\n");
    assert!((c.px_per_mm - Config::default().px_per_mm * 2.0).abs() < 1e-9);
    assert!(!c.natural && c.three_finger_drag);
    assert!((Config::with_file("speed = 99").px_per_mm - Config::default().px_per_mm * 3.0).abs() < 1e-9);
    assert_eq!(Config::with_file("").natural, Config::default().natural);
}

#[test]
fn natural_off_scrolls_the_other_way() {
    let mut e = Engine::new(Config { natural: false, ..Config::default() });
    e.down(0, 20.0, 40.0, 0.0);
    e.down(1, 40.0, 40.0, 0.0);
    let mut v = 0.0;
    for i in 1..=10 {
        let y = 40.0 - 2.0 * i as f64;
        for o in e.moved(0, 20.0, y, 0.01 * i as f64).into_iter().chain(e.moved(1, 40.0, y, 0.01 * i as f64)) {
            if let Out::Scroll(_, dy) = o {
                v += dy;
            }
        }
    }
    assert!(v > 200.0, "fingers up = wheel up without natural scrolling: {v}");
}

#[test]
fn a_two_finger_flick_glides_a_sensible_distance() {
    // both fingers of a frame arrive at the same time, as from a real touchscreen: 28 mm in 0.14 s
    let mut e = engine();
    e.down(0, 20.0, 60.0, 0.0);
    e.down(1, 40.0, 60.0, 0.0);
    let mut total = 0.0;
    for i in 1..=14 {
        let (y, t) = (60.0 - 2.0 * i as f64, 0.01 * i as f64);
        for o in e.moved(0, 20.0, y, t).into_iter().chain(e.moved(1, 40.0, y, t)) {
            if let Out::Scroll(_, dy) = o {
                total += dy;
            }
        }
    }
    e.up(0, 0.15);
    e.up(1, 0.15);
    let swipe = total;
    for i in 1..200 {
        for o in e.tick(0.15 + 0.008 * i as f64) {
            if let Out::Scroll(_, dy) = o {
                total += dy;
            }
        }
    }
    let notches = -total / 120.0;
    assert!(swipe < 0.0 && notches > 5.0 && notches < 30.0, "swipe {swipe}, with glide {notches} notches");
}
