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
    pinch_close_ratio: float = 0.28
    pinch_open_ratio: float = 0.43
    right_click_hold_seconds: float = 0.72
    drag_distance: float = 34.0
    palm_hold_seconds: float = 1.05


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
        self._dragging = False
        self._right_click_sent = False
        self._palm_started_at: float | None = None
        self._palm_latched = False

    @property
    def dragging(self) -> bool:
        return self._dragging

    def set_paused(self, paused: bool) -> GestureSnapshot:
        actions: list[GestureAction] = []
        if paused and self._dragging:
            actions.append(GestureAction(ActionKind.LEFT_UP, self._pinch_start))
        self.paused = paused
        self._reset_pinch()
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
        palm_open: bool,
    ) -> GestureSnapshot:
        actions: list[GestureAction] = []

        if not hand_visible or pointer is None or pinch_ratio is None:
            if self._dragging:
                actions.append(GestureAction(ActionKind.LEFT_UP, self._pinch_start))
            self._reset_pinch()
            self._reset_palm()
            label = "En pausa" if self.paused else "Buscando una mano"
            return GestureSnapshot(tuple(actions), label, self.paused)

        palm_action = self._update_palm(now, palm_open)
        if palm_action:
            paused_snapshot = self.toggle_paused()
            return GestureSnapshot(
                paused_snapshot.actions,
                "Pausa activada" if self.paused else "Control reanudado",
                self.paused,
            )

        if self.paused:
            self._reset_pinch()
            return GestureSnapshot((), "En pausa · palma abierta o F8 para reanudar", True)

        if self._pinched:
            pinch_now = pinch_ratio < self.settings.pinch_open_ratio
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

        if not self._dragging and not self._right_click_sent:
            if moved >= self.settings.drag_distance:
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

    def _update_palm(self, now: float, palm_open: bool) -> bool:
        if not palm_open:
            self._reset_palm()
            return False
        if self._palm_latched:
            return False
        if self._palm_started_at is None:
            self._palm_started_at = now
            return False
        if now - self._palm_started_at >= self.settings.palm_hold_seconds:
            self._palm_latched = True
            return True
        return False

    def _reset_palm(self) -> None:
        self._palm_started_at = None
        self._palm_latched = False

    def _reset_pinch(self) -> None:
        self._pinched = False
        self._pinch_started_at = 0.0
        self._pinch_start = None
        self._dragging = False
        self._right_click_sent = False
