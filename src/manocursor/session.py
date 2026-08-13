from __future__ import annotations

import queue
import threading
import time
from dataclasses import dataclass

import cv2
import numpy as np

from .config import AppConfig
from .geometry import ActiveRegion, ExponentialSmoother, Point, map_to_screen
from .gestures import ActionKind, GestureEngine, GestureSnapshot
from .pointer import WindowsPointer, f8_is_pressed
from .tracking import HandObservation, HandTracker, draw_overlay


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
        self._thread = threading.Thread(target=self._run, name="ManoCursorCamera", daemon=True)
        self._thread.start()

    def stop(self, timeout: float = 4.0) -> None:
        self._stop_event.set()
        if self._thread and self._thread.is_alive():
            self._thread.join(timeout=timeout)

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
            engine = GestureEngine()
            last_frame_time = time.perf_counter()
            fps = 0.0
            last_f8 = False
            last_label = "En pausa"

            while not self._stop_event.is_set():
                region, command_snapshot = self._drain_commands(engine)
                self._region = region
                self._execute_snapshot(pointer, command_snapshot)
                if command_snapshot:
                    last_label = command_snapshot.label

                pressed = f8_is_pressed()
                if pressed and not last_f8:
                    snapshot = engine.toggle_paused()
                    self._execute_snapshot(pointer, snapshot)
                    last_label = snapshot.label
                last_f8 = pressed

                ok, frame = capture.read()
                if not ok or frame is None:
                    raise RuntimeError(
                        "La cámara dejó de entregar imagen. Reinicia Camo o selecciona otra cámara."
                    )
                if self.config.mirror:
                    frame = cv2.flip(frame, 1)

                now = time.perf_counter()
                observation = tracker.process(frame, round(now * 1000))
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
                        palm_open=observation.palm_open,
                    )
                else:
                    smoother.reset()
                    snapshot = engine.update(
                        now=now,
                        hand_visible=False,
                        pointer=None,
                        pinch_ratio=None,
                        palm_open=False,
                    )
                self._execute_snapshot(pointer, snapshot)
                last_label = snapshot.label

                delta = max(now - last_frame_time, 0.0001)
                instant_fps = 1.0 / delta
                fps = instant_fps if fps == 0.0 else fps * 0.88 + instant_fps * 0.12
                last_frame_time = now
                annotated = draw_overlay(
                    frame,
                    observation,
                    self._region,
                    status=last_label,
                    paused=engine.paused,
                    fps=fps,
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
