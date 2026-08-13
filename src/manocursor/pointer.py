from __future__ import annotations

import ctypes
import os
from ctypes import wintypes

from .geometry import Point
from .gestures import ActionKind, GestureAction


MOUSEEVENTF_LEFTDOWN = 0x0002
MOUSEEVENTF_LEFTUP = 0x0004
MOUSEEVENTF_RIGHTDOWN = 0x0008
MOUSEEVENTF_RIGHTUP = 0x0010


class WindowsPointer:
    """Capa mínima sobre la API de entrada de Windows."""

    def __init__(self) -> None:
        if os.name != "nt":
            raise OSError("ManoCursor solo controla el cursor en Windows")
        self._user32 = ctypes.windll.user32
        try:
            self._user32.SetProcessDPIAware()
        except AttributeError:
            pass
        self.left_is_down = False

    def screen_size(self) -> tuple[int, int]:
        return self._user32.GetSystemMetrics(0), self._user32.GetSystemMetrics(1)

    def execute(self, action: GestureAction) -> None:
        if action.point is not None:
            self.move(action.point)
        if action.kind == ActionKind.LEFT_CLICK:
            self._mouse_event(MOUSEEVENTF_LEFTDOWN)
            self._mouse_event(MOUSEEVENTF_LEFTUP)
        elif action.kind == ActionKind.LEFT_DOWN and not self.left_is_down:
            self._mouse_event(MOUSEEVENTF_LEFTDOWN)
            self.left_is_down = True
        elif action.kind == ActionKind.LEFT_UP and self.left_is_down:
            self._mouse_event(MOUSEEVENTF_LEFTUP)
            self.left_is_down = False
        elif action.kind == ActionKind.RIGHT_CLICK:
            self._mouse_event(MOUSEEVENTF_RIGHTDOWN)
            self._mouse_event(MOUSEEVENTF_RIGHTUP)

    def move(self, point: Point) -> None:
        self._user32.SetCursorPos(round(point.x), round(point.y))

    def release_all(self) -> None:
        if self.left_is_down:
            self._mouse_event(MOUSEEVENTF_LEFTUP)
            self.left_is_down = False

    def _mouse_event(self, flags: int) -> None:
        self._user32.mouse_event(
            wintypes.DWORD(flags),
            wintypes.DWORD(0),
            wintypes.DWORD(0),
            wintypes.DWORD(0),
            ctypes.c_void_p(),
        )


def f8_is_pressed() -> bool:
    if os.name != "nt":
        return False
    return bool(ctypes.windll.user32.GetAsyncKeyState(0x77) & 0x8000)
