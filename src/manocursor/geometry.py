from __future__ import annotations

import math
from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class Point:
    x: float
    y: float


@dataclass(frozen=True, slots=True)
class ActiveRegion:
    x_min: float
    y_min: float
    x_max: float
    y_max: float

    @property
    def width(self) -> float:
        return self.x_max - self.x_min

    @property
    def height(self) -> float:
        return self.y_max - self.y_min

    def is_valid(self, minimum_size: float = 0.15) -> bool:
        return self.width >= minimum_size and self.height >= minimum_size


def clamp(value: float, minimum: float, maximum: float) -> float:
    return max(minimum, min(value, maximum))


def distance(first: Point, second: Point) -> float:
    return math.hypot(first.x - second.x, first.y - second.y)


def map_to_screen(
    point: Point,
    region: ActiveRegion,
    screen_width: int,
    screen_height: int,
) -> Point:
    if not region.is_valid():
        raise ValueError("La región activa es demasiado pequeña")
    normalized_x = clamp((point.x - region.x_min) / region.width, 0.0, 1.0)
    normalized_y = clamp((point.y - region.y_min) / region.height, 0.0, 1.0)
    return Point(
        round(normalized_x * max(screen_width - 1, 0)),
        round(normalized_y * max(screen_height - 1, 0)),
    )


class ExponentialSmoother:
    """Filtro sencillo: valores bajos dan más estabilidad y más retardo."""

    def __init__(self, responsiveness: float = 0.34) -> None:
        self.responsiveness = clamp(responsiveness, 0.01, 1.0)
        self._value: Point | None = None

    def reset(self) -> None:
        self._value = None

    def update(self, point: Point) -> Point:
        if self._value is None:
            self._value = point
            return point
        alpha = self.responsiveness
        self._value = Point(
            self._value.x + alpha * (point.x - self._value.x),
            self._value.y + alpha * (point.y - self._value.y),
        )
        return self._value
