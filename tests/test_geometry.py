from manocursor.geometry import ActiveRegion, ExponentialSmoother, Point, map_to_screen


def test_map_to_screen_clamps_outside_region() -> None:
    region = ActiveRegion(0.2, 0.1, 0.8, 0.9)
    assert map_to_screen(Point(0.2, 0.1), region, 1920, 1080) == Point(0, 0)
    assert map_to_screen(Point(0.8, 0.9), region, 1920, 1080) == Point(1919, 1079)
    assert map_to_screen(Point(-1.0, 2.0), region, 1920, 1080) == Point(0, 1079)


def test_smoother_reduces_a_large_jump() -> None:
    smoother = ExponentialSmoother(0.25)
    assert smoother.update(Point(0, 0)) == Point(0, 0)
    assert smoother.update(Point(100, 80)) == Point(25, 20)
    smoother.reset()
    assert smoother.update(Point(100, 80)) == Point(100, 80)


def test_invalid_region_is_rejected() -> None:
    region = ActiveRegion(0.4, 0.4, 0.45, 0.45)
    try:
        map_to_screen(Point(0.4, 0.4), region, 100, 100)
    except ValueError as error:
        assert "región" in str(error).lower()
    else:
        raise AssertionError("Se esperaba ValueError")
