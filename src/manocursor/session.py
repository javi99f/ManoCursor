from __future__ import annotations

import queue
import threading
import time
from collections import deque
from dataclasses import dataclass

import cv2
import numpy as np

from .config import AppConfig
from .geometry import ActiveRegion, ExponentialSmoother, Point, map_to_screen
from .gestures import ActionKind, GestureEngine, GestureSettings, GestureSnapshot
from .pointer import F8HotkeyMonitor, WindowsPointer
from .tracking import (
    HandObservation,
    HandTracker,
    draw_overlay,
    mirror_observation,
    resize_to_max_width,
)


@dataclass(frozen=True, slots=True)
class SessionUpdate:
    frame_rgb: np.ndarray | None
    status: str
    paused: bool
    hand_visible: bool
    fps: float
    error: str | None = None


class ControlSession:
    def __init__(self, config: AppConfig) -> None:
        self.config = config
        self.updates: queue.Queue[SessionUpdate] = queue.Queue(maxsize=2)
        self._commands: queue.SimpleQueue[tuple[str, object | None]] = queue.SimpleQueue()
        self._stop_event = threading.Event()
        self._thread: threading.Thread | None = None
        self._hotkey_monitor: F8HotkeyMonitor | None = None
        self._latest_lock = threading.Lock()
        self._latest_hand_point: Point | None = None
        self._region = ActiveRegion(
            config.region_x_min,
            config.region_y_min,
            config.region_x_max,
            config.region_y_max,
        )

    @property
    def running(self) -> bool:
        return bool(self._thread and self._thread.is_alive())

    def start(self) -> None:
        if self.running:
            return
        self._stop_event.clear()
        self._hotkey_monitor = F8HotkeyMonitor(self.request_toggle_pause)
        self._hotkey_monitor.start()
        self._thread = threading.Thread(target=self._run, name="ManoCursorCamera", daemon=True)
        self._thread.start()

    def stop(self, timeout: float = 4.0) -> None:
        self._stop_event.set()
        if self._thread and self._thread.is_alive():
            self._thread.join(timeout=timeout)
        if self._hotkey_monitor:
            self._hotkey_monitor.stop()
            self._hotkey_monitor = None

    def request_toggle_pause(self) -> None:
        self._commands.put(("toggle_pause", None))

    def request_pause(self, paused: bool) -> None:
        self._commands.put(("set_paused", paused))

    def set_region(self, region: ActiveRegion) -> None:
        if not region.is_valid():
            raise ValueError("La región calibrada es demasiado pequeña")
        self._commands.put(("set_region", region))

    def latest_hand_point(self) -> Point | None:
        with self._latest_lock:
            return self._latest_hand_point

    def _emit(self, update: SessionUpdate) -> None:
        try:
            self.updates.put_nowait(update)
        except queue.Full:
            try:
                self.updates.get_nowait()
            except queue.Empty:
                pass
            self.updates.put_nowait(update)

    def _run(self) -> None:
        capture: cv2.VideoCapture | None = None
        tracker: HandTracker | None = None
        pointer: WindowsPointer | None = None
        try:
            backend = cv2.CAP_DSHOW if hasattr(cv2, "CAP_DSHOW") else cv2.CAP_ANY
            capture = cv2.VideoCapture(self.config.camera_index, backend)
            capture.set(cv2.CAP_PROP_FRAME_WIDTH, self.config.camera_width)
            capture.set(cv2.CAP_PROP_FRAME_HEIGHT, self.config.camera_height)
            capture.set(cv2.CAP_PROP_FPS, self.config.camera_fps)
            capture.set(cv2.CAP_PROP_BUFFERSIZE, 1)
            if not capture.isOpened():
                raise RuntimeError(
                    f"No se pudo abrir la cámara {self.config.camera_index}. "
                    "Comprueba Camo y prueba otro número de cámara."
                )

            tracker = HandTracker()
            pointer = WindowsPointer()
            screen_width, screen_height = pointer.screen_size()
            smoother = ExponentialSmoother(self.config.smoothing)
            engine = GestureEngine(
                GestureSettings(
                    pinch_close_ratio=self.config.pinch_sensitivity,
                    pinch_open_ratio=min(self.config.pinch_sensitivity + 0.16, 0.72),
                )
            )
            fps = 0.0
            frame_times: deque[float] = deque(maxlen=60)
            last_label = "En pausa"
            last_preview_time = 0.0
            preview_interval = 1.0 / 30.0

            while not self._stop_event.is_set():
                region, command_snapshot = self._drain_commands(engine)
                self._region = region
                self._execute_snapshot(pointer, command_snapshot)
                if command_snapshot:
                    last_label = command_snapshot.label

                ok, frame = capture.read()
                if not ok or frame is None:
                    raise RuntimeError(
                        "La cámara dejó de entregar imagen. Reinicia Camo o selecciona otra cámara."
                    )
                now = time.perf_counter()
                observation = tracker.process(frame, round(now * 1000))
                if observation and self.config.mirror:
                    observation = mirror_observation(observation)
                with self._latest_lock:
                    self._latest_hand_point = observation.pointer if observation else None

                if observation:
                    mapped = map_to_screen(
                        observation.pointer,
                        self._region,
                        screen_width,
                        screen_height,
                    )
                    smoothed = smoother.update(mapped)
                    snapshot = engine.update(
                        now=now,
                        hand_visible=True,
                        pointer=smoothed,
                        pinch_ratio=observation.pinch_ratio,
                    )
                else:
                    smoother.reset()
                    snapshot = engine.update(
                        now=now,
                        hand_visible=False,
                        pointer=None,
                        pinch_ratio=None,
                    )
                self._execute_snapshot(pointer, snapshot)
                last_label = snapshot.label
                frame_times.append(now)
                if len(frame_times) >= 2:
                    elapsed = max(frame_times[-1] - frame_times[0], 0.0001)
                    fps = (len(frame_times) - 1) / elapsed
                if now - last_preview_time < preview_interval:
                    continue
                last_preview_time = now
                preview_frame = resize_to_max_width(
                    frame,
                    400,
                    interpolation=cv2.INTER_LINEAR,
                )
                if self.config.mirror:
                    preview_frame = cv2.flip(preview_frame, 1)
                annotated = draw_overlay(
                    preview_frame,
                    observation,
                    self._region,
                    status=last_label,
                    paused=engine.paused,
                    fps=fps,
                    pinch_threshold=self.config.pinch_sensitivity,
                )
                self._emit(
                    SessionUpdate(
                        frame_rgb=cv2.cvtColor(annotated, cv2.COLOR_BGR2RGB),
                        status=last_label,
                        paused=engine.paused,
                        hand_visible=observation is not None,
                        fps=fps,
                    )
                )
        except Exception as error:
            self._emit(
                SessionUpdate(
                    frame_rgb=None,
                    status="Error",
                    paused=True,
                    hand_visible=False,
                    fps=0.0,
                    error=str(error),
                )
            )
        finally:
            if pointer:
                pointer.release_all()
            if tracker:
                tracker.close()
            if capture:
                capture.release()
            with self._latest_lock:
                self._latest_hand_point = None

    def _drain_commands(
        self,
        engine: GestureEngine,
    ) -> tuple[ActiveRegion, GestureSnapshot | None]:
        region = self._region
        latest_snapshot: GestureSnapshot | None = None
        while True:
            try:
                command, value = self._commands.get_nowait()
            except queue.Empty:
                break
            if command == "toggle_pause":
                latest_snapshot = engine.toggle_paused()
            elif command == "set_paused":
                latest_snapshot = engine.set_paused(bool(value))
            elif command == "set_region" and isinstance(value, ActiveRegion):
                region = value
        return region, latest_snapshot

    @staticmethod
    def _execute_snapshot(pointer: WindowsPointer, snapshot: GestureSnapshot | None) -> None:
        if not snapshot:
            return
        for action in snapshot.actions:
            if action.kind != ActionKind.PAUSE_CHANGED:
                pointer.execute(action)
