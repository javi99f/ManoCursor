import numpy as np

from manocursor.tracking import HandTracker, resource_path


def test_model_loads_and_blank_frame_has_no_hand() -> None:
    model = resource_path("assets/hand_landmarker.task")
    assert model.exists()
    tracker = HandTracker(model)
    try:
        frame = np.zeros((240, 320, 3), dtype=np.uint8)
        assert tracker.process(frame, 1) is None
    finally:
        tracker.close()
