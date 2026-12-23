//! Tests of the trackpad gestures, fed whole frames every 8 ms as a touchscreen sends them.
use super::*;

const DT: f64 = 0.008;

/// The engine with a clock and everything it sent.
struct Pad {
    e: Engine,
    t: f64,
    out: Vec<Out>,
}

impl Pad {
    fn new(cfg: Config) -> Self {
        Pad { e: Engine::new(cfg), t: 0.0, out: Vec::new() }
    }
    fn frame(&mut self, c: &[Change]) {
        self.t += DT;
        self.out.extend(self.e.frame(c, self.t));
    }
    fn down(&mut self, at: &[(f64, f64)]) {
        let c: Vec<_> = at.iter().enumerate().map(|(i, p)| Change::Down(i, p.0, p.1)).collect();
        self.frame(&c);
    }
    /// Every finger i goes from `at[i]` by `by[i]` in `n` even frames.
    fn slide(&mut self, at: &[(f64, f64)], by: &[(f64, f64)], n: usize) {
        for s in 1..=n {
            let k = s as f64 / n as f64;
            let c: Vec<_> = (0..at.len())
                .filter(|i| by[*i] != (0.0, 0.0))
                .map(|i| Change::Move(i, at[i].0 + by[i].0 * k, at[i].1 + by[i].1 * k))
                .collect();
            self.frame(&c);
        }
    }
    fn up(&mut self, n: usize) {
        let c: Vec<_> = (0..n).map(Change::Up).collect();
        self.frame(&c);
    }
    /// Time passes without touches.
    fn wait(&mut self, s: f64) {
        for _ in 0..(s / DT) as usize {
            self.t += DT;
            self.out.extend(self.e.tick(self.t));
        }
    }
    fn tap(&mut self, at: &[(f64, f64)]) {
        self.down(at);
        self.t += 0.05;
        self.up(at.len());
    }
    fn moved(&self) -> (i32, i32) {
        self.out.iter().fold((0, 0), |a, o| if let Out::Move(x, y) = o { (a.0 + x, a.1 + y) } else { a })
    }
    fn scrolled(&self) -> (f64, f64) {
        self.out.iter().fold((0.0, 0.0), |a, o| if let Out::Scroll(h, v) = o { (a.0 + h, a.1 + v) } else { a })
    }
    fn buttons(&self) -> Vec<Out> {
        self.out.iter().filter(|o| matches!(o, Out::Button(..) | Out::Click(_))).copied().collect()
    }
}

fn pad() -> Pad {
    Pad::new(Config::default())
}

const PRESS: Out = Out::Button(Btn::Left, true);
const LET_GO: Out = Out::Button(Btn::Left, false);
const A: (f64, f64) = (40.0, 50.0);
const TWO: [(f64, f64); 2] = [(40.0, 50.0), (60.0, 50.0)];
const STACKED: [(f64, f64); 2] = [(40.0, 40.0), (40.0, 60.0)];

#[test]
fn taps_click_by_finger_count() {
    let mut p = pad();
    p.tap(&[A]);
    p.wait(0.3);
    assert_eq!(p.out, [PRESS, LET_GO]);
    let mut p = pad();
    p.tap(&TWO);
    assert_eq!(p.out, [Out::Click(Btn::Right)]);
    let mut p = pad();
    p.tap(&[A, (55.0, 50.0), (70.0, 50.0)]);
    assert_eq!(p.out, [Out::Click(Btn::Middle)]);
    // without tap-drag a tap clicks at once
    let mut p = Pad::new(Config { tap_drag: false, ..Config::default() });
    p.tap(&[A]);
    assert_eq!(p.out, [Out::Click(Btn::Left)]);
}

#[test]
fn a_double_tap_is_two_whole_clicks() {
    let mut p = pad();
    p.tap(&[A]);
    p.wait(0.06);
    p.tap(&[A]);
    p.wait(0.3);
    assert_eq!(p.out, [PRESS, LET_GO, PRESS, LET_GO]);
}

#[test]
fn a_tap_with_a_rolling_finger_does_not_move_the_pointer() {
    let mut p = pad();
    p.down(&[A]);
    p.slide(&[A], &[(0.25, 0.1)], 4);
    p.up(1);
    assert_eq!(p.out, [PRESS]);
}

#[test]
fn holding_still_does_nothing() {
    let mut p = pad();
    p.down(&[A]);
    p.wait(0.6);
    p.up(1);
    p.wait(0.3);
    assert!(p.out.is_empty(), "{:?}", p.out);
}

#[test]
fn a_tap_drag_is_one_press() {
    // one press only: a click and a press would be a double click (a dragged title bar maximised the window)
    let mut p = pad();
    p.tap(&[A]);
    p.wait(0.08);
    p.down(&[A]);
    p.slide(&[A], &[(25.0, 10.0)], 20);
    p.wait(0.5);
    p.up(1);
    assert_eq!(p.buttons(), [PRESS, LET_GO]);
    assert_eq!((p.out[0], *p.out.last().unwrap()), (PRESS, LET_GO));
    assert!(p.moved().0 > 60);
    // too late after the tap: only a pointer move
    let mut p = pad();
    p.tap(&[A]);
    p.wait(0.4);
    p.down(&[A]);
    p.slide(&[A], &[(25.0, 0.0)], 20);
    p.up(1);
    assert_eq!(p.out[..2], [PRESS, LET_GO]);
    assert_eq!(p.buttons().len(), 2);
}

#[test]
fn faster_moves_go_further_at_any_touch_rate() {
    let dist = |n: usize| {
        let mut p = Pad::new(Config { system_accel: false, ..Config::default() });
        p.down(&[A]);
        p.slide(&[A], &[(30.0, 0.0)], n);
        p.moved().0
    };
    assert!(dist(8) > dist(100) * 2, "fast {} slow {}", dist(8), dist(100));
    // the same swipe seen by a 120 Hz and a 240 Hz touchscreen
    let rate = |hz: f64| {
        let mut e = Engine::new(Config::default());
        e.frame(&[Change::Down(0, 0.0, 0.0)], 0.0);
        let n = (0.2 * hz) as usize;
        (1..=n)
            .flat_map(|i| e.frame(&[Change::Move(0, 40.0 * i as f64 / n as f64, 0.0)], i as f64 / hz))
            .map(|o| if let Out::Move(x, _) = o { x } else { 0 })
            .sum::<i32>() as f64
    };
    assert!((rate(120.0) / rate(240.0) - 1.0).abs() < 0.06, "{} {}", rate(120.0), rate(240.0));
}

#[test]
fn two_fingers_scroll_the_content_their_way() {
    for at in [TWO, STACKED] {
        let mut p = pad();
        p.down(&at);
        p.slide(&at, &[(0.0, -20.0); 2], 40);
        assert!(p.scrolled().1 < -150.0, "fingers up = wheel down: {:?}", p.scrolled());
        assert!(p.moved() == (0, 0) && p.buttons().is_empty());
    }
    let mut p = Pad::new(Config { natural: false, ..Config::default() });
    p.down(&TWO);
    p.slide(&TWO, &[(0.0, -20.0); 2], 40);
    assert!(p.scrolled().1 > 150.0);
}

#[test]
fn a_hard_flick_is_a_scroll_from_its_first_frame() {
    // 5 mm a frame: finger by finger this looked like a resting thumb or a pinch
    for at in [TWO, STACKED] {
        let mut p = pad();
        p.down(&at);
        p.slide(&at, &[(0.0, -25.0); 2], 5);
        p.up(2);
        p.wait(3.0);
        assert!(p.out.iter().all(|o| matches!(o, Out::Scroll(..))), "{:?}", p.out);
        let notches = -p.scrolled().1 / 120.0;
        assert!(notches > 8.0 && notches < 60.0, "{notches} notches");
        assert!(!p.e.busy(), "the glide ends");
    }
}

#[test]
fn stopping_before_the_lift_does_not_glide() {
    let mut p = pad();
    p.down(&TWO);
    p.slide(&TWO, &[(0.0, -20.0); 2], 10);
    p.wait(0.3);
    let before = p.scrolled();
    p.up(2);
    p.wait(1.0);
    assert_eq!(p.scrolled(), before);
}

#[test]
fn a_touch_stops_the_glide_without_clicking() {
    let mut p = pad();
    p.down(&TWO);
    p.slide(&TWO, &[(0.0, -20.0); 2], 8);
    p.up(2);
    p.wait(0.1);
    assert!(p.e.busy());
    p.tap(&[A]);
    let n = p.out.len();
    p.wait(1.0);
    assert!(p.out.len() == n && p.buttons().is_empty(), "{:?}", p.buttons());
}

#[test]
fn a_crooked_scroll_stays_straight() {
    let mut p = pad();
    p.down(&TWO);
    p.slide(&TWO, &[(4.0, -25.0); 2], 40);
    assert_eq!(p.scrolled().0, 0.0);
    let mut p = pad();
    p.down(&TWO);
    p.slide(&TWO, &[(20.0, -20.0); 2], 40);
    assert!(p.scrolled().0 < -100.0 && p.scrolled().1 < -100.0, "a diagonal goes both ways: {:?}", p.scrolled());
}

#[test]
fn fingers_apart_zoom_in_together_zoom_out() {
    let zoom = |d: f64| {
        let mut p = pad();
        p.down(&TWO);
        p.slide(&TWO, &[(-d, 0.0), (d, 0.0)], 25);
        assert!(p.out.iter().all(|o| matches!(o, Out::Zoom(_))), "{:?}", p.out);
        p.out.iter().map(|o| if let Out::Zoom(n) = o { *n } else { 0 }).sum::<i32>()
    };
    assert!(zoom(15.0) >= 2 && zoom(-8.0) <= -1);
}

#[test]
fn a_resting_thumb_is_ignored() {
    let at = [(40.0, 80.0), (60.0, 40.0)];
    let mut p = pad();
    p.down(&at);
    p.slide(&at, &[(0.0, 0.0), (25.0, 0.0)], 25);
    assert!(p.moved().0 > 100 && p.scrolled() == (0.0, 0.0), "{:?}", p.moved());
}

#[test]
fn the_last_finger_of_a_scroll_does_not_move_the_pointer() {
    let mut p = pad();
    p.down(&TWO);
    p.slide(&TWO, &[(0.0, -10.0); 2], 10);
    p.frame(&[Change::Up(1)]);
    p.slide(&[(40.0, 40.0)], &[(10.0, 0.0)], 10);
    assert_eq!(p.moved(), (0, 0));
}

#[test]
fn three_fingers_drag_only_when_switched_on() {
    let at = [A, (55.0, 50.0), (70.0, 50.0)];
    let run = |on: bool| {
        let mut p = Pad::new(Config { three_finger_drag: on, ..Config::default() });
        p.down(&at);
        p.slide(&at, &[(20.0, 0.0); 3], 20);
        p.frame(&[Change::Up(2)]);
        p.frame(&[Change::Up(0), Change::Up(1)]);
        p.wait(0.5);
        p
    };
    assert_eq!(run(true).buttons(), [PRESS, LET_GO]);
    assert!(run(true).moved().0 > 60);
    assert_eq!(run(false).out, [Out::Swipe(Way::Right)]);
}

#[test]
fn three_or_four_fingers_swipe_once() {
    let at = [A, (55.0, 50.0), (70.0, 50.0), (85.0, 52.0)];
    let run = |n: usize, by: (f64, f64)| {
        let mut p = Pad::new(Config::default());
        p.down(&at[..n]);
        p.slide(&at[..n], &vec![by; n], 20);
        p.up(n);
        p.wait(0.5);
        p.out
    };
    for n in [3, 4] {
        for (by, way) in [
            ((0.0, -30.0), Way::Up),
            ((4.0, 25.0), Way::Down),
            ((-40.0, 5.0), Way::Left),
            ((15.0, 0.0), Way::Right),
        ] {
            assert_eq!(run(n, by), [Out::Swipe(way)], "{n} fingers {by:?}");
        }
        assert!(run(n, (0.0, -6.0)).is_empty(), "too short");
        assert!(run(n, (20.0, 20.0)).is_empty(), "neither way");
    }
}

#[test]
fn the_pointer_curve_rises_and_the_settings_file_counts() {
    let c = Config::default();
    assert!(c.pointer_gain(5.0) < c.px_per_mm * 0.6 && c.pointer_gain(500.0) > c.px_per_mm * 3.0);
    assert!((1..60).all(|i| c.pointer_gain(i as f64 * 10.0) >= c.pointer_gain((i - 1) as f64 * 10.0)));
    let f = Config::with_file(
        "speed = 2\nnatural = off  # like a wheel\nthree_finger_drag = on\ntap_drag = off\nbogus = 7\n",
    );
    assert!((f.px_per_mm - c.px_per_mm * 2.0).abs() < 1e-9);
    assert!(!f.natural && f.three_finger_drag && !f.tap_drag);
    assert!(Config::with_file("speed = fast").tap_drag);
    let small = Config { screen: 0.5, ..Config::default() };
    assert!((small.pointer_gain(100.0) * 2.0 - c.pointer_gain(100.0)).abs() < 1e-9);
    assert_eq!(Config::with_file("phone_speed = 0.7").phone_speed, 0.7);
}
