from __future__ import annotations

import sys
from dataclasses import dataclass
from pathlib import Path

import cv2
import mediapipe as mp
import numpy as np

from .geometry import ActiveRegion, Point, distance


@dataclass(frozen=True, slots=True)
class HandObservation:
    pointer: Point
    pinch_ratio: float
    palm_open: bool
    landmarks: tuple[Point, ...]
    handedness: str


def resource_path(relative_path: str) -> Path:
    frozen_root = getattr(sys, "_MEIPASS", None)
    if frozen_root:
        return Path(frozen_root) / relative_path
    return Path(__file__).resolve().parents[2] / relative_path


def _open_palm(landmarks: tuple[Point, ...], pinch_ratio: float) -> bool:
    wrist = landmarks[0]
    finger_pairs = ((8, 6), (12, 10), (16, 14), (20, 18))
    fingers_extended = all(
        distance(landmarks[tip], wrist) > distance(landmarks[pip], wrist) * 1.12
        for tip, pip in finger_pairs
    )
    return fingers_extended and pinch_ratio > 0.55


class HandTracker:
    def __init__(self, model_path: Path | None = None) -> None:
        self.model_path = model_path or resource_path("assets/hand_landmarker.task")
        if not self.model_path.exists():
            raise FileNotFoundError(f"No se encuentra el modelo: {self.model_path}")
        options = mp.tasks.vision.HandLandmarkerOptions(
            base_options=mp.tasks.BaseOptions(model_asset_path=str(self.model_path)),
            running_mode=mp.tasks.vision.RunningMode.VIDEO,
            num_hands=1,
            min_hand_detection_confidence=0.55,
            min_hand_presence_confidence=0.55,
            min_tracking_confidence=0.55,
        )
        self._landmarker = mp.tasks.vision.HandLandmarker.create_from_options(options)
        self._last_timestamp_ms = -1

    def process(self, frame_bgr: np.ndarray, timestamp_ms: int) -> HandObservation | None:
        timestamp_ms = max(timestamp_ms, self._last_timestamp_ms + 1)
        self._last_timestamp_ms = timestamp_ms
        rgb = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2RGB)
        media_image = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb)
        result = self._landmarker.detect_for_video(media_image, timestamp_ms)
        if not result.hand_landmarks:
            return None

        raw_landmarks = result.hand_landmarks[0]
        landmarks = tuple(Point(float(item.x), float(item.y)) for item in raw_landmarks)
        palm_width = max(distance(landmarks[5], landmarks[17]), 0.04)
        pinch_ratio = distance(landmarks[4], landmarks[8]) / palm_width
        handedness = ""
        if result.handedness and result.handedness[0]:
            handedness = result.handedness[0][0].category_name or ""
        return HandObservation(
            pointer=landmarks[8],
            pinch_ratio=pinch_ratio,
            palm_open=_open_palm(landmarks, pinch_ratio),
            landmarks=landmarks,
            handedness=handedness,
        )

    def close(self) -> None:
        self._landmarker.close()


def draw_overlay(
    frame: np.ndarray,
    observation: HandObservation | None,
    region: ActiveRegion,
    *,
    status: str,
    paused: bool,
    fps: float,
) -> np.ndarray:
    height, width = frame.shape[:2]
    overlay = frame.copy()
    color = (84, 214, 190) if not paused else (107, 114, 128)

    top_left = (round(region.x_min * width), round(region.y_min * height))
    bottom_right = (round(region.x_max * width), round(region.y_max * height))
    cv2.rectangle(overlay, top_left, bottom_right, color, 2, cv2.LINE_AA)

    if observation:
        coordinates = [
            (round(point.x * width), round(point.y * height))
            for point in observation.landmarks
        ]
        for connection in mp.tasks.vision.HandLandmarksConnections.HAND_CONNECTIONS:
            cv2.line(
                overlay,
                coordinates[connection.start],
                coordinates[connection.end],
                (235, 239, 245),
                2,
                cv2.LINE_AA,
            )
        for index, coordinate in enumerate(coordinates):
            point_color = (64, 224, 208) if index in (4, 8) else (59, 130, 246)
            radius = 7 if index in (4, 8) else 3
            cv2.circle(overlay, coordinate, radius, point_color, -1, cv2.LINE_AA)
        cv2.line(overlay, coordinates[4], coordinates[8], (64, 224, 208), 3, cv2.LINE_AA)

    cv2.rectangle(overlay, (0, 0), (width, 54), (11, 18, 32), -1)
    cv2.putText(
        overlay,
        status,
        (18, 34),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.65,
        (240, 244, 250),
        2,
        cv2.LINE_AA,
    )
    cv2.putText(
        overlay,
        f"{fps:.0f} FPS",
        (max(width - 105, 10), 34),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.55,
        color,
        2,
        cv2.LINE_AA,
    )
    return overlay
