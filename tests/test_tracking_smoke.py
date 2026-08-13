import time

import cv2
import numpy as np
import pytest

from manocursor.geometry import Point
from manocursor.tracking import (
    HandObservation,
    HandTracker,
    mirror_observation,
    resource_path,
)


def test_model_loads_and_blank_frame_has_no_hand() -> None:
    model = resource_path("assets/hand_landmarker.task")
    assert model.exists()
    tracker = HandTracker(model)
    try:
        frame = np.zeros((240, 320, 3), dtype=np.uint8)
        started = time.perf_counter()
        assert tracker.process(frame, 1) is None
        assert time.perf_counter() - started < 0.10
        assert tracker.wait_for_first_detection(timeout=2.0)
        assert tracker.completed_detections >= 1
        assert tracker.process(frame, 2) is None
    finally:
        tracker.close()


def test_live_stream_accepts_next_frame_without_waiting_for_a_result() -> None:
    tracker = HandTracker(detection_interval=4)
    frame = np.zeros((240, 320, 3), dtype=np.uint8)
    try:
        started = time.perf_counter()
        assert tracker.process(frame, 1) is None
        assert tracker.process(frame, 2) is None
        elapsed = time.perf_counter() - started
        assert elapsed < 0.10
        assert tracker.wait_for_first_detection(timeout=2.0)
    finally:
        tracker.close()


def test_optical_flow_tracks_intermediate_landmarks() -> None:
    rng = np.random.default_rng(7)
    first = rng.integers(0, 256, size=(240, 320), dtype=np.uint8)
    shift_x, shift_y = 4.0, 3.0
    transform = np.float32(((1, 0, shift_x), (0, 1, shift_y)))
    second = cv2.warpAffine(first, transform, (320, 240), borderMode=cv2.BORDER_REFLECT)
    landmarks = tuple(
        Point(0.25 + (index % 5) * 0.09, 0.24 + (index // 5) * 0.11)
        for index in range(21)
    )

    tracker = HandTracker()
    try:
        tracker._set_flow_anchor(first, landmarks, "Right")
        observation = tracker._track_with_optical_flow(second)
    finally:
        tracker.close()

    assert observation is not None
    assert observation.tracked_optically
    assert observation.handedness == "Right"
    assert observation.pointer.x == pytest.approx(
        landmarks[8].x + shift_x / 319,
        abs=0.006,
    )
    assert observation.pointer.y == pytest.approx(
        landmarks[8].y + shift_y / 239,
        abs=0.006,
    )


def test_mirror_observation_flips_x_without_changing_pinch() -> None:
    landmarks = tuple(Point(index / 40, index / 50) for index in range(21))
    observation = HandObservation(
        pointer=landmarks[8],
        pinch_ratio=0.25,
        landmarks=landmarks,
        handedness="Right",
        tracked_optically=True,
    )
    mirrored = mirror_observation(observation)
    assert mirrored.pointer.x == pytest.approx(1.0 - observation.pointer.x)
    assert mirrored.pointer.y == observation.pointer.y
    assert mirrored.pinch_ratio == observation.pinch_ratio
    assert mirrored.tracked_optically
