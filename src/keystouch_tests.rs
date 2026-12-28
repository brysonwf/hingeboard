use super::*;
use evdev::{AbsoluteAxisType as A, EventType, InputEvent};

fn now() -> Now {
    Now { shown: true, locked: Some(false), covered: false, dark: false, finger: false }
}

#[test]
fn only_a_keyboard_that_is_seen_has_the_touchscreen() {
    for held in [false, true] {
        assert!(ours(held, &now()));
        assert!(!ours(held, &Now { shown: false, ..now() }));
        assert!(!ours(held, &Now { locked: Some(true), ..now() }));
        assert!(!ours(held, &Now { locked: None, ..now() }));
        assert!(!ours(held, &Now { covered: true, ..now() }));
        assert!(!ours(held, &Now { dark: true, ..now() }));
    }
}

#[test]
fn taken_between_touches_only() {
    assert!(!ours(false, &Now { finger: true, ..now() }));
    assert!(ours(true, &Now { finger: true, ..now() }));
}

#[test]
fn the_switch_of_this_screen() {
    let dir = std::env::temp_dir().join(format!("hb-drm-{}", std::process::id()));
    for card in ["card0-DSI-1", "card0-DSI-2"] {
        std::fs::create_dir_all(dir.join(card)).unwrap();
    }
    std::fs::write(dir.join("card0-DSI-2/dpms"), "On\n").unwrap();
    assert_eq!(dpms(&dir, "DSI-2"), Some(dir.join("card0-DSI-2/dpms")));
    assert_eq!(dpms(&dir, "DSI-1"), None);
    std::fs::remove_dir_all(dir).unwrap();
}

#[test]
fn several_fingers_and_a_quick_change_of_finger() {
    let mut d = Decoder::new((0.0, 100.0), (0.0, 200.0), 0);
    let mut say = |changes: &[(A, i32)]| {
        for (axis, v) in changes {
            assert!(d.feed(&InputEvent::new(EventType::ABSOLUTE, axis.0, *v)).is_none());
        }
        let frame = d.feed(&InputEvent::new(EventType::SYNCHRONIZATION, 0, 0));
        let said = frame.map_or(vec![], |f| f.fingers).into_iter().map(|f| match f {
            Finger::Down(i, x, y) => format!("down {i} {x} {y}"),
            Finger::Move(i, x, y) => format!("move {i} {x} {y}"),
            Finger::Up(i) => format!("up {i}"),
        });
        (said.collect::<Vec<_>>().join(", "), d.busy())
    };
    let (slot, id, x, y) = (A::ABS_MT_SLOT, A::ABS_MT_TRACKING_ID, A::ABS_MT_POSITION_X, A::ABS_MT_POSITION_Y);
    let two = [(slot, 0), (id, 5), (x, 50), (y, 50), (slot, 1), (id, 6), (x, 25), (y, 100)];
    assert_eq!(say(&two), ("down 0 0.5 0.25, down 1 0.25 0.5".into(), true));
    assert_eq!(say(&[(x, 75)]), ("move 1 0.75 0.5".into(), true));
    assert_eq!(say(&[(id, 7)]), ("up 1, down 1 0.75 0.5".into(), true));
    assert_eq!(say(&[(id, -1)]), ("up 1".into(), true));
    assert_eq!(say(&[(slot, 0), (id, -1)]), ("up 0".into(), false));
}
