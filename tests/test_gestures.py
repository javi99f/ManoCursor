from manocursor.geometry import Point
from manocursor.gestures import ActionKind, GestureEngine


OPEN = 1.0
CLOSED = 0.1


def kinds(snapshot):
    return [action.kind for action in snapshot.actions]


def active_engine() -> GestureEngine:
    engine = GestureEngine()
    engine.set_paused(False)
    return engine


def release_pinch(
    engine: GestureEngine,
    *,
    now: float,
    point: Point,
):
    engine.update(now=now, hand_visible=True, pointer=point, pinch_ratio=OPEN)
    return engine.update(
        now=now + 0.06,
        hand_visible=True,
        pointer=point,
        pinch_ratio=OPEN,
    )


def test_short_pinch_is_left_click() -> None:
    engine = active_engine()
    point = Point(400, 300)
    engine.update(now=0.0, hand_visible=True, pointer=point, pinch_ratio=CLOSED)
    result = release_pinch(engine, now=0.2, point=point)
    assert kinds(result) == [ActionKind.MOVE, ActionKind.LEFT_CLICK]
    assert result.label == "Clic izquierdo"


def test_two_short_pinches_produce_two_left_clicks() -> None:
    engine = active_engine()
    point = Point(400, 300)
    clicks = 0
    for start in (0.0, 0.24):
        engine.update(now=start, hand_visible=True, pointer=point, pinch_ratio=CLOSED)
        result = release_pinch(engine, now=start + 0.12, point=point)
        clicks += kinds(result).count(ActionKind.LEFT_CLICK)
    assert clicks == 2


def test_stationary_hold_is_right_click_without_left_click() -> None:
    engine = active_engine()
    point = Point(500, 350)
    engine.update(now=0.0, hand_visible=True, pointer=point, pinch_ratio=CLOSED)
    held = engine.update(now=0.8, hand_visible=True, pointer=point, pinch_ratio=CLOSED)
    released = release_pinch(engine, now=0.9, point=point)
    assert kinds(held) == [ActionKind.MOVE, ActionKind.RIGHT_CLICK]
    assert ActionKind.LEFT_CLICK not in kinds(released)


def test_moving_hold_drags_and_releases() -> None:
    engine = active_engine()
    start = Point(100, 100)
    end = Point(160, 100)
    engine.update(now=0.0, hand_visible=True, pointer=start, pinch_ratio=CLOSED)
    dragging = engine.update(now=0.2, hand_visible=True, pointer=end, pinch_ratio=CLOSED)
    released = release_pinch(engine, now=0.4, point=end)
    assert kinds(dragging) == [ActionKind.MOVE, ActionKind.LEFT_DOWN, ActionKind.MOVE]
    assert kinds(released) == [ActionKind.MOVE, ActionKind.LEFT_UP]


def test_losing_hand_during_drag_releases_button() -> None:
    engine = active_engine()
    engine.update(now=0.0, hand_visible=True, pointer=Point(100, 100), pinch_ratio=CLOSED)
    engine.update(now=0.2, hand_visible=True, pointer=Point(150, 100), pinch_ratio=CLOSED)
    transient = engine.update(now=0.3, hand_visible=False, pointer=None, pinch_ratio=None)
    lost = engine.update(now=0.43, hand_visible=False, pointer=None, pinch_ratio=None)
    assert ActionKind.LEFT_UP not in kinds(transient)
    assert ActionKind.LEFT_UP in kinds(lost)
    assert not engine.dragging


def test_open_hand_does_not_pause() -> None:
    engine = active_engine()
    point = Point(200, 200)
    for now in (0.0, 1.1, 2.5):
        result = engine.update(
            now=now,
            hand_visible=True,
            pointer=point,
            pinch_ratio=OPEN,
        )
        assert not result.paused
        assert ActionKind.PAUSE_CHANGED not in kinds(result)


def test_less_closed_pinch_is_recognized() -> None:
    engine = active_engine()
    point = Point(350, 280)
    started = engine.update(
        now=0.0,
        hand_visible=True,
        pointer=point,
        pinch_ratio=0.39,
    )
    result = release_pinch(engine, now=0.15, point=point)
    assert started.label == "Pinza detectada"
    assert ActionKind.LEFT_CLICK in kinds(result)


def test_brief_pinch_movement_stays_a_click() -> None:
    engine = active_engine()
    start = Point(100, 100)
    moved = Point(190, 100)
    engine.update(now=0.0, hand_visible=True, pointer=start, pinch_ratio=CLOSED)
    before_drag_delay = engine.update(
        now=0.08,
        hand_visible=True,
        pointer=moved,
        pinch_ratio=CLOSED,
    )
    released = release_pinch(engine, now=0.10, point=moved)
    assert ActionKind.LEFT_DOWN not in kinds(before_drag_delay)
    assert ActionKind.LEFT_CLICK in kinds(released)


def test_one_open_frame_does_not_end_the_pinch() -> None:
    engine = active_engine()
    point = Point(350, 280)
    engine.update(now=0.0, hand_visible=True, pointer=point, pinch_ratio=CLOSED)
    flicker = engine.update(now=0.20, hand_visible=True, pointer=point, pinch_ratio=OPEN)
    recovered = engine.update(now=0.22, hand_visible=True, pointer=point, pinch_ratio=CLOSED)
    released = release_pinch(engine, now=0.30, point=point)
    assert ActionKind.LEFT_CLICK not in kinds(flicker)
    assert ActionKind.LEFT_CLICK not in kinds(recovered)
    assert ActionKind.LEFT_CLICK in kinds(released)


def test_release_near_hold_limit_stays_left_click() -> None:
    engine = active_engine()
    point = Point(350, 280)
    engine.update(now=0.0, hand_visible=True, pointer=point, pinch_ratio=CLOSED)
    release_started = engine.update(
        now=0.70,
        hand_visible=True,
        pointer=point,
        pinch_ratio=OPEN,
    )
    released = engine.update(
        now=0.76,
        hand_visible=True,
        pointer=point,
        pinch_ratio=OPEN,
    )
    assert ActionKind.RIGHT_CLICK not in kinds(release_started)
    assert ActionKind.RIGHT_CLICK not in kinds(released)
    assert ActionKind.LEFT_CLICK in kinds(released)
