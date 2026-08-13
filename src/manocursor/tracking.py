from __future__ import annotations

import queue
import sys
import threading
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
    landmarks: tuple[Point, ...]
    handedness: str
    tracked_optically: bool = False


@dataclass(frozen=True, slots=True)
class _DetectionResult:
    observation: HandObservation | None
    gray: np.ndarray
    timestamp_ms: int
    error: Exception | None = None


def resource_path(relative_path: str) -> Path:
    frozen_root = getattr(sys, "_MEIPASS", None)
    if frozen_root:
        return Path(frozen_root) / relative_path
    return Path(__file__).resolve().parents[2] / relative_path


def resize_to_max_width(
    frame: np.ndarray,
    max_width: int,
    *,
    interpolation: int = cv2.INTER_AREA,
) -> np.ndarray:
    height, width = frame.shape[:2]
    if width <= max_width:
        return frame
    scale = max_width / width
    return cv2.resize(
        frame,
        (max_width, max(1, round(height * scale))),
        interpolation=interpolation,
    )


def _observation_from_landmarks(
    landmarks: tuple[Point, ...],
    handedness: str,
    *,
    tracked_optically: bool,
) -> HandObservation:
    palm_width = max(distance(landmarks[5], landmarks[17]), 0.04)
    pinch_ratio = distance(landmarks[4], landmarks[8]) / palm_width
    return HandObservation(
        pointer=landmarks[8],
        pinch_ratio=pinch_ratio,
        landmarks=landmarks,
        handedness=handedness,
        tracked_optically=tracked_optically,
    )


def mirror_observation(observation: HandObservation) -> HandObservation:
    mirrored_landmarks = tuple(
        Point(1.0 - point.x, point.y)
        for point in observation.landmarks
    )
    return HandObservation(
        pointer=mirrored_landmarks[8],
        pinch_ratio=observation.pinch_ratio,
        landmarks=mirrored_landmarks,
        handedness=observation.handedness,
        tracked_optically=observation.tracked_optically,
    )


class HandTracker:
    """MediaPipe reanclado con flujo óptico para aprovechar cámaras de 60 FPS."""

    _FLOW_CRITICAL_POINTS = (0, 4, 5, 8, 9, 12, 17, 20)
    _DETECTION_MAX_WIDTH = 960
    _FLOW_MAX_WIDTH = 480

    def __init__(
        self,
        model_path: Path | None = None,
        *,
        detection_interval: int = 10,
    ) -> None:
        self.model_path = model_path or resource_path("assets/hand_landmarker.task")
        if not self.model_path.exists():
            raise FileNotFoundError(f"No se encuentra el modelo: {self.model_path}")
        options = mp.tasks.vision.HandLandmarkerOptions(
            base_options=mp.tasks.BaseOptions(model_asset_path=str(self.model_path)),
            running_mode=mp.tasks.vision.RunningMode.LIVE_STREAM,
            num_hands=1,
            min_hand_detection_confidence=0.55,
            min_hand_presence_confidence=0.55,
            min_tracking_confidence=0.55,
            result_callback=self._handle_detection_result,
        )
        self._landmarker = mp.tasks.vision.HandLandmarker.create_from_options(options)
        self._last_timestamp_ms = -1
        self._detection_interval = max(1, int(detection_interval))
        self._flow_gray: np.ndarray | None = None
        self._flow_points: np.ndarray | None = None
        self._flow_handedness = ""
        self._results: queue.Queue[_DetectionResult] = queue.Queue(maxsize=1)
        self._first_detection_finished = threading.Event()
        self._pending_lock = threading.Lock()
        self._pending_grays: dict[int, np.ndarray] = {}
        self._submitted_frames = 0
        self._completed_detections = 0
        self._missed_detections = 0

    @property
    def completed_detections(self) -> int:
        return self._completed_detections

    def wait_for_first_detection(self, timeout: float = 3.0) -> bool:
        return self._first_detection_finished.wait(timeout=max(0.0, timeout))

    def process(self, frame_bgr: np.ndarray, timestamp_ms: int) -> HandObservation | None:
        latest_result = self._take_latest_result()
        latest_observation: HandObservation | None = None
        if latest_result is not None:
            if latest_result.error is not None:
                raise RuntimeError("El detector de mano dejó de funcionar") from latest_result.error
            latest_observation = latest_result.observation
            if latest_observation is None:
                self._missed_detections += 1
                if self._missed_detections >= 2:
                    self._clear_flow()
            else:
                self._missed_detections = 0
                self._set_flow_anchor(
                    latest_result.gray,
                    latest_observation.landmarks,
                    latest_observation.handedness,
                )

        observation: HandObservation | None = None
        gray: np.ndarray | None = None
        if self._flow_points is not None:
            gray = self._flow_gray_from_frame(frame_bgr)
            observation = self._track_with_optical_flow(gray)
            if observation is None:
                self._clear_flow()
                observation = latest_observation

        if self._submitted_frames % self._detection_interval == 0:
            if gray is None:
                gray = self._flow_gray_from_frame(frame_bgr)
            detection_frame = resize_to_max_width(frame_bgr, self._DETECTION_MAX_WIDTH)
            self._submit_detection(detection_frame, gray, timestamp_ms)
        self._submitted_frames += 1
        return observation

    def _flow_gray_from_frame(self, frame_bgr: np.ndarray) -> np.ndarray:
        flow_frame = resize_to_max_width(frame_bgr, self._FLOW_MAX_WIDTH)
        return cv2.cvtColor(flow_frame, cv2.COLOR_BGR2GRAY)

    def _submit_detection(
        self,
        frame_bgr: np.ndarray,
        gray: np.ndarray,
        timestamp_ms: int,
    ) -> None:
        timestamp_ms = max(timestamp_ms, self._last_timestamp_ms + 1)
        self._last_timestamp_ms = timestamp_ms
        rgb = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2RGB)
        media_image = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb)
        with self._pending_lock:
            self._pending_grays[timestamp_ms] = gray
            if len(self._pending_grays) > 24:
                oldest = sorted(self._pending_grays)[:-24]
                for key in oldest:
                    self._pending_grays.pop(key, None)
        self._landmarker.detect_async(media_image, timestamp_ms)

    def _handle_detection_result(
        self,
        result,
        input_image,
        timestamp_ms: int,
    ) -> None:
        del input_image
        with self._pending_lock:
            gray = self._pending_grays.pop(timestamp_ms, None)
            stale = [key for key in self._pending_grays if key < timestamp_ms]
            for key in stale:
                self._pending_grays.pop(key, None)
        if gray is None:
            return
        try:
            observation = self._observation_from_result(result)
            detection_result = _DetectionResult(
                observation=observation,
                gray=gray,
                timestamp_ms=timestamp_ms,
            )
        except Exception as error:
            detection_result = _DetectionResult(
                observation=None,
                gray=gray,
                timestamp_ms=timestamp_ms,
                error=error,
            )
        self._completed_detections += 1
        self._offer_latest_result(detection_result)
        self._first_detection_finished.set()

    def _offer_latest_result(self, result: _DetectionResult) -> None:
        try:
            self._results.put_nowait(result)
            return
        except queue.Full:
            pass
        try:
            self._results.get_nowait()
        except queue.Empty:
            pass
        try:
            self._results.put_nowait(result)
        except queue.Full:
            pass

    def _take_latest_result(self) -> _DetectionResult | None:
        latest: _DetectionResult | None = None
        while True:
            try:
                latest = self._results.get_nowait()
            except queue.Empty:
                return latest

    @staticmethod
    def _observation_from_result(result) -> HandObservation | None:
        if not result.hand_landmarks:
            return None

        raw_landmarks = result.hand_landmarks[0]
        landmarks = tuple(Point(float(item.x), float(item.y)) for item in raw_landmarks)
        handedness = ""
        if result.handedness and result.handedness[0]:
            handedness = result.handedness[0][0].category_name or ""
        return _observation_from_landmarks(
            landmarks,
            handedness,
            tracked_optically=False,
        )

    def _track_with_optical_flow(self, gray: np.ndarray) -> HandObservation | None:
        if self._flow_gray is None or self._flow_points is None:
            return None
        next_points, status, _errors = cv2.calcOpticalFlowPyrLK(
            self._flow_gray,
            gray,
            self._flow_points,
            None,
            winSize=(21, 21),
            maxLevel=3,
            criteria=(
                cv2.TERM_CRITERIA_EPS | cv2.TERM_CRITERIA_COUNT,
                20,
                0.01,
            ),
        )
        if next_points is None or status is None:
            return None
        valid = status.reshape(-1).astype(bool)
        if valid.size != 21 or int(valid.sum()) < 17:
            return None
        if not all(valid[index] for index in self._FLOW_CRITICAL_POINTS):
            return None

        tracked = next_points.reshape(-1, 2)
        previous = self._flow_points.reshape(-1, 2)
        tracked[~valid] = previous[~valid]
        height, width = gray.shape[:2]
        tracked[:, 0] = np.clip(tracked[:, 0], 0, max(width - 1, 0))
        tracked[:, 1] = np.clip(tracked[:, 1], 0, max(height - 1, 0))
        x_scale = max(width - 1, 1)
        y_scale = max(height - 1, 1)
        landmarks = tuple(
            Point(float(x / x_scale), float(y / y_scale))
            for x, y in tracked
        )
        self._flow_gray = gray
        self._flow_points = tracked.astype(np.float32).reshape(-1, 1, 2)
        return _observation_from_landmarks(
            landmarks,
            self._flow_handedness,
            tracked_optically=True,
        )

    def _set_flow_anchor(
        self,
        gray: np.ndarray,
        landmarks: tuple[Point, ...],
        handedness: str,
    ) -> None:
        height, width = gray.shape[:2]
        self._flow_gray = gray
        self._flow_points = np.array(
            [
                (point.x * max(width - 1, 1), point.y * max(height - 1, 1))
                for point in landmarks
            ],
            dtype=np.float32,
        ).reshape(-1, 1, 2)
        self._flow_handedness = handedness

    def _clear_flow(self) -> None:
        self._flow_gray = None
        self._flow_points = None
        self._flow_handedness = ""

    def close(self) -> None:
        self._landmarker.close()
        with self._pending_lock:
            self._pending_grays.clear()
        self._clear_flow()


def draw_overlay(
    frame: np.ndarray,
    observation: HandObservation | None,
    region: ActiveRegion,
    *,
    status: str,
    paused: bool,
    fps: float,
    pinch_threshold: float = 0.40,
) -> np.ndarray:
    height, width = frame.shape[:2]
    overlay = frame.copy()
    color = (84, 214, 190) if not paused else (107, 114, 128)

    top_left = (round(region.x_min * width), round(region.y_min * height))
    bottom_right = (round(region.x_max * width), round(region.y_max * height))
    cv2.rectangle(overlay, top_left, bottom_right, color, 2, cv2.LINE_AA)

    if observation:
        pinch_color = (
            (34, 211, 238)
            if observation.pinch_ratio <= pinch_threshold
            else (64, 224, 208)
        )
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
            point_color = pinch_color if index in (4, 8) else (59, 130, 246)
            radius = 7 if index in (4, 8) else 3
            cv2.circle(overlay, coordinate, radius, point_color, -1, cv2.LINE_AA)
        cv2.line(overlay, coordinates[4], coordinates[8], pinch_color, 3, cv2.LINE_AA)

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
