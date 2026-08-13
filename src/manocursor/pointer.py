from __future__ import annotations

import ctypes
import os
import threading
from ctypes import wintypes
from typing import Callable

from .geometry import Point
from .gestures import ActionKind, GestureAction


MOUSEEVENTF_LEFTDOWN = 0x0002
MOUSEEVENTF_LEFTUP = 0x0004
MOUSEEVENTF_RIGHTDOWN = 0x0008
MOUSEEVENTF_RIGHTUP = 0x0010
WM_HOTKEY = 0x0312
PM_REMOVE = 0x0001
MOD_NOREPEAT = 0x4000
VK_F8 = 0x77
HOTKEY_ID = 0x4D43


def enable_dpi_awareness() -> None:
    if os.name != "nt":
        return
    try:
        ctypes.windll.user32.SetProcessDPIAware()
    except AttributeError:
        pass


class WindowsPointer:
    """Capa mínima sobre la API de entrada de Windows."""

    def __init__(self) -> None:
        if os.name != "nt":
            raise OSError("ManoCursor solo controla el cursor en Windows")
        self._user32 = ctypes.windll.user32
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


class F8HotkeyMonitor:
    """Recibe F8 globalmente sin consultar el teclado dentro del bucle de vídeo."""

    def __init__(self, callback: Callable[[], None]) -> None:
        self._callback = callback
        self._thread: threading.Thread | None = None
        self._thread_id = 0
        self._ready = threading.Event()
        self._stop_event = threading.Event()
        self.available = False

    def start(self) -> bool:
        if os.name != "nt":
            return False
        if self._thread and self._thread.is_alive():
            return self.available
        self._ready.clear()
        self._stop_event.clear()
        self._thread = threading.Thread(
            target=self._run,
            name="ManoCursorF8",
            daemon=True,
        )
        self._thread.start()
        self._ready.wait(timeout=2.0)
        return self.available

    def stop(self) -> None:
        thread = self._thread
        if not thread:
            return
        if thread.is_alive():
            self._stop_event.set()
            thread.join(timeout=2.0)
        self._thread = None
        self._thread_id = 0
        self.available = False

    def _run(self) -> None:
        user32 = ctypes.windll.user32
        kernel32 = ctypes.windll.kernel32
        self._thread_id = int(kernel32.GetCurrentThreadId())
        registered = bool(
            user32.RegisterHotKey(
                None,
                HOTKEY_ID,
                MOD_NOREPEAT,
                VK_F8,
            )
        )
        self.available = registered
        self._ready.set()
        if not registered:
            return
        message = wintypes.MSG()
        try:
            while not self._stop_event.is_set():
                while user32.PeekMessageW(
                    ctypes.byref(message),
                    None,
                    WM_HOTKEY,
                    WM_HOTKEY,
                    PM_REMOVE,
                ):
                    if message.wParam == HOTKEY_ID:
                        self._callback()
                self._stop_event.wait(0.01)
        finally:
            user32.UnregisterHotKey(None, HOTKEY_ID)
