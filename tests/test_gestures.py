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


def test_short_pinch_is_left_click() -> None:
    engine = active_engine()
    point = Point(400, 300)
    engine.update(now=0.0, hand_visible=True, pointer=point, pinch_ratio=CLOSED, palm_open=False)
    result = engine.update(now=0.2, hand_visible=True, pointer=point, pinch_ratio=OPEN, palm_open=False)
    assert kinds(result) == [ActionKind.MOVE, ActionKind.LEFT_CLICK]
    assert result.label == "Clic izquierdo"


def test_two_short_pinches_produce_two_left_clicks() -> None:
    engine = active_engine()
    point = Point(400, 300)
    clicks = 0
    for start in (0.0, 0.24):
        engine.update(now=start, hand_visible=True, pointer=point, pinch_ratio=CLOSED, palm_open=False)
        result = engine.update(now=start + 0.12, hand_visible=True, pointer=point, pinch_ratio=OPEN, palm_open=False)
        clicks += kinds(result).count(ActionKind.LEFT_CLICK)
    assert clicks == 2


def test_stationary_hold_is_right_click_without_left_click() -> None:
    engine = active_engine()
    point = Point(500, 350)
    engine.update(now=0.0, hand_visible=True, pointer=point, pinch_ratio=CLOSED, palm_open=False)
    held = engine.update(now=0.8, hand_visible=True, pointer=point, pinch_ratio=CLOSED, palm_open=False)
    released = engine.update(now=0.9, hand_visible=True, pointer=point, pinch_ratio=OPEN, palm_open=False)
    assert kinds(held) == [ActionKind.MOVE, ActionKind.RIGHT_CLICK]
    assert ActionKind.LEFT_CLICK not in kinds(released)


def test_moving_hold_drags_and_releases() -> None:
    engine = active_engine()
    start = Point(100, 100)
    end = Point(160, 100)
    engine.update(now=0.0, hand_visible=True, pointer=start, pinch_ratio=CLOSED, palm_open=False)
    dragging = engine.update(now=0.2, hand_visible=True, pointer=end, pinch_ratio=CLOSED, palm_open=False)
    released = engine.update(now=0.4, hand_visible=True, pointer=end, pinch_ratio=OPEN, palm_open=False)
    assert kinds(dragging) == [ActionKind.MOVE, ActionKind.LEFT_DOWN, ActionKind.MOVE]
    assert kinds(released) == [ActionKind.MOVE, ActionKind.LEFT_UP]


def test_losing_hand_during_drag_releases_button() -> None:
    engine = active_engine()
    engine.update(now=0.0, hand_visible=True, pointer=Point(100, 100), pinch_ratio=CLOSED, palm_open=False)
    engine.update(now=0.2, hand_visible=True, pointer=Point(150, 100), pinch_ratio=CLOSED, palm_open=False)
    lost = engine.update(now=0.3, hand_visible=False, pointer=None, pinch_ratio=None, palm_open=False)
    assert ActionKind.LEFT_UP in kinds(lost)
    assert not engine.dragging


def test_open_palm_toggles_pause_only_once_until_closed() -> None:
    engine = active_engine()
    point = Point(200, 200)
    engine.update(now=0.0, hand_visible=True, pointer=point, pinch_ratio=OPEN, palm_open=True)
    paused = engine.update(now=1.1, hand_visible=True, pointer=point, pinch_ratio=OPEN, palm_open=True)
    still_paused = engine.update(now=2.5, hand_visible=True, pointer=point, pinch_ratio=OPEN, palm_open=True)
    assert paused.paused
    assert ActionKind.PAUSE_CHANGED in kinds(paused)
    assert still_paused.paused
    assert ActionKind.PAUSE_CHANGED not in kinds(still_paused)
