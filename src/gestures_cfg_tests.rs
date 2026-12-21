//! Tests of the trackpad's curves and settings file.
use super::*;

/// libinput 1.28 filter-mouse.c, pointer_accel_profile_linear at speed 0 (units/ms in, factor out).
fn libinput(s: f64) -> f64 {
    let f = if s < 0.07 {
        10.0 * s + 0.3
    } else if s < 0.4 {
        1.0
    } else {
        1.1 * (s - 0.4) + 1.0
    };
    f.min(2.0)
}

#[test]
fn what_arrives_is_our_curve_whatever_the_speed() {
    for screen in [0.5, 1.0] {
        let c = Config { screen, ..Config::default() };
        for v in (1..80).map(|i| i as f64 * 8.0) {
            let sent = c.pointer_send(v);
            let arrives = sent * libinput(v * sent / 1000.0);
            assert!((arrives / c.pointer_gain(v) - 1.0).abs() < 0.02, "{v} mm/s: {arrives} for {}", c.pointer_gain(v));
        }
    }
    let flat = Config { system_accel: false, ..Config::default() };
    assert_eq!(flat.pointer_send(200.0), flat.pointer_gain(200.0));
}
