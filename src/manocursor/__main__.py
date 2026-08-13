from __future__ import annotations

import multiprocessing
import os
import sys
import tempfile
from pathlib import Path

from manocursor import __version__


def _smoke_log_path() -> Path:
    if "--smoke-log" in sys.argv:
        index = sys.argv.index("--smoke-log")
        if index + 1 < len(sys.argv):
            return Path(sys.argv[index + 1])
    configured = os.environ.get("MANOCURSOR_SMOKE_LOG")
    if configured:
        return Path(configured)
    return Path(tempfile.gettempdir()) / "ManoCursor-smoke.log"


def _append_smoke_log(message: str) -> None:
    path = _smoke_log_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as stream:
        stream.write(message + "\n")
        stream.flush()


def _run_smoke_test() -> None:
    _append_smoke_log("inicio")
    import numpy as np

    _append_smoke_log("numpy-importado")
    from manocursor.tracking import HandTracker

    _append_smoke_log("tracking-importado")
    tracker = HandTracker()
    _append_smoke_log("modelo-cargado")
    try:
        frame = np.zeros((120, 160, 3), dtype=np.uint8)
        _append_smoke_log("antes-inferencia")
        tracker.process(frame, 1)
        if not tracker.wait_for_first_detection(timeout=10.0):
            raise RuntimeError("El detector no terminó la primera inferencia")
        if tracker.process(frame, 2) is not None:
            raise RuntimeError("Se detectó una mano en una imagen vacía")
        _append_smoke_log("inferencia-correcta")
    finally:
        _append_smoke_log("antes-cierre")
        tracker.close()
        _append_smoke_log("cierre-correcto")


def main() -> None:
    multiprocessing.freeze_support()
    from manocursor.pointer import enable_dpi_awareness

    enable_dpi_awareness()
    if "--version" in sys.argv:
        print(__version__)
        return
    if "--smoke-test" in sys.argv:
        _run_smoke_test()
        return
    from manocursor.ui import run_app

    run_app()


if __name__ == "__main__":
    main()
