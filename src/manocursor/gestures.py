from __future__ import annotations

from dataclasses import dataclass
from enum import Enum

from .geometry import Point, distance


class ActionKind(str, Enum):
    MOVE = "move"
    LEFT_CLICK = "left_click"
    LEFT_DOWN = "left_down"
    LEFT_UP = "left_up"
    RIGHT_CLICK = "right_click"
    PAUSE_CHANGED = "pause_changed"


@dataclass(frozen=True, slots=True)
class GestureAction:
    kind: ActionKind
    point: Point | None = None


@dataclass(frozen=True, slots=True)
class GestureSettings:
    pinch_close_ratio: float = 0.40
    pinch_open_ratio: float = 0.56
    pinch_release_seconds: float = 0.045
    right_click_hold_seconds: float = 0.72
    drag_hold_seconds: float = 0.18
    drag_distance: float = 48.0
    lost_hand_grace_seconds: float = 0.12


@dataclass(frozen=True, slots=True)
class GestureSnapshot:
    actions: tuple[GestureAction, ...]
    label: str
    paused: bool


class GestureEngine:
    """Convierte observaciones continuas en acciones discretas del ratón."""

    def __init__(self, settings: GestureSettings | None = None) -> None:
        self.settings = settings or GestureSettings()
        self.paused = True
        self._pinched = False
        self._pinch_started_at = 0.0
        self._pinch_start: Point | None = None
        self._pinch_release_started_at: float | None = None
        self._dragging = False
        self._right_click_sent = False
        self._hand_lost_at: float | None = None

    @property
    def dragging(self) -> bool:
        return self._dragging

    def set_paused(self, paused: bool) -> GestureSnapshot:
        actions: list[GestureAction] = []
        if paused and self._dragging:
            actions.append(GestureAction(ActionKind.LEFT_UP, self._pinch_start))
        self.paused = paused
        self._reset_pinch()
        self._hand_lost_at = None
        actions.append(GestureAction(ActionKind.PAUSE_CHANGED))
        return GestureSnapshot(tuple(actions), "En pausa" if paused else "Control activo", paused)

    def toggle_paused(self) -> GestureSnapshot:
        return self.set_paused(not self.paused)

    def update(
        self,
        *,
        now: float,
        hand_visible: bool,
        pointer: Point | None,
        pinch_ratio: float | None,
    ) -> GestureSnapshot:
        actions: list[GestureAction] = []

        if not hand_visible or pointer is None or pinch_ratio is None:
            if self._hand_lost_at is None:
                self._hand_lost_at = now
            if now - self._hand_lost_at < self.settings.lost_hand_grace_seconds:
                label = "En pausa · pulsa F8 para reanudar" if self.paused else "Manteniendo gesto…"
                return GestureSnapshot((), label, self.paused)
            if self._dragging:
                actions.append(GestureAction(ActionKind.LEFT_UP, self._pinch_start))
            self._reset_pinch()
            label = "En pausa" if self.paused else "Buscando una mano"
            return GestureSnapshot(tuple(actions), label, self.paused)

        self._hand_lost_at = None

        if self.paused:
            self._reset_pinch()
            return GestureSnapshot((), "En pausa · pulsa F8 o el botón para reanudar", True)

        if self._pinched:
            if pinch_ratio >= self.settings.pinch_open_ratio:
                if self._pinch_release_started_at is None:
                    self._pinch_release_started_at = now
                pinch_now = (
                    now - self._pinch_release_started_at
                    < self.settings.pinch_release_seconds
                )
            else:
                self._pinch_release_started_at = None
                pinch_now = True
        else:
            pinch_now = pinch_ratio <= self.settings.pinch_close_ratio

        if not self._pinched:
            if pinch_now:
                self._pinched = True
                self._pinch_started_at = now
                self._pinch_start = pointer
                return GestureSnapshot((), "Pinza detectada", False)
            actions.append(GestureAction(ActionKind.MOVE, pointer))
            return GestureSnapshot(tuple(actions), "Moviendo cursor", False)

        start = self._pinch_start or pointer
        held_for = now - self._pinch_started_at
        moved = distance(start, pointer)
        release_pending = self._pinch_release_started_at is not None

        if not self._dragging and not self._right_click_sent and not release_pending:
            if (
                held_for >= self.settings.drag_hold_seconds
                and moved >= self.settings.drag_distance
            ):
                self._dragging = True
                actions.extend(
                    (
                        GestureAction(ActionKind.MOVE, start),
                        GestureAction(ActionKind.LEFT_DOWN, start),
                        GestureAction(ActionKind.MOVE, pointer),
                    )
                )
            elif held_for >= self.settings.right_click_hold_seconds:
                self._right_click_sent = True
                actions.extend(
                    (
                        GestureAction(ActionKind.MOVE, start),
                        GestureAction(ActionKind.RIGHT_CLICK, start),
                    )
                )
        elif self._dragging:
            actions.append(GestureAction(ActionKind.MOVE, pointer))

        if not pinch_now:
            if self._dragging:
                actions.append(GestureAction(ActionKind.LEFT_UP, pointer))
                label = "Arrastre terminado"
            elif self._right_click_sent:
                label = "Clic derecho"
            else:
                actions.extend(
                    (
                        GestureAction(ActionKind.MOVE, start),
                        GestureAction(ActionKind.LEFT_CLICK, start),
                    )
                )
                label = "Clic izquierdo"
            self._reset_pinch()
            return GestureSnapshot(tuple(actions), label, False)

        if self._dragging:
            label = "Arrastrando"
        elif self._right_click_sent:
            label = "Suelta la pinza"
        else:
            remaining = max(0.0, self.settings.right_click_hold_seconds - held_for)
            label = f"Mantén {remaining:.1f} s para clic derecho"
        return GestureSnapshot(tuple(actions), label, False)

    def _reset_pinch(self) -> None:
        self._pinched = False
        self._pinch_started_at = 0.0
        self._pinch_start = None
        self._pinch_release_started_at = None
        self._dragging = False
        self._right_click_sent = False
