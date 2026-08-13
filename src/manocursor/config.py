from __future__ import annotations

import json
import os
from dataclasses import asdict, dataclass, fields
from pathlib import Path


APP_NAME = "ManoCursor"
REPOSITORY = "javi99f/ManoCursor"
REPOSITORY_URL = f"https://github.com/{REPOSITORY}"
LATEST_RELEASE_API = f"https://api.github.com/repos/{REPOSITORY}/releases/latest"


@dataclass(slots=True)
class AppConfig:
    """Preferencias persistentes y seguras de la aplicación."""

    camera_index: int = 0
    camera_width: int = 1280
    camera_height: int = 720
    camera_fps: int = 60
    mirror: bool = True
    smoothing: float = 0.34
    pinch_sensitivity: float = 0.40
    region_x_min: float = 0.16
    region_y_min: float = 0.12
    region_x_max: float = 0.84
    region_y_max: float = 0.82
    check_updates: bool = True

    def sanitize(self) -> AppConfig:
        self.camera_index = max(0, min(int(self.camera_index), 12))
        self.camera_width = max(320, min(int(self.camera_width), 3840))
        self.camera_height = max(240, min(int(self.camera_height), 2160))
        self.camera_fps = max(15, min(int(self.camera_fps), 120))
        self.smoothing = max(0.08, min(float(self.smoothing), 0.90))
        self.pinch_sensitivity = max(0.28, min(float(self.pinch_sensitivity), 0.52))
        self.region_x_min = max(0.0, min(float(self.region_x_min), 0.80))
        self.region_y_min = max(0.0, min(float(self.region_y_min), 0.80))
        self.region_x_max = max(0.20, min(float(self.region_x_max), 1.0))
        self.region_y_max = max(0.20, min(float(self.region_y_max), 1.0))
        if self.region_x_max - self.region_x_min < 0.15:
            self.region_x_min, self.region_x_max = 0.16, 0.84
        if self.region_y_max - self.region_y_min < 0.15:
            self.region_y_min, self.region_y_max = 0.12, 0.82
        self.mirror = bool(self.mirror)
        self.check_updates = bool(self.check_updates)
        return self


def config_directory() -> Path:
    local_app_data = os.environ.get("LOCALAPPDATA")
    base = Path(local_app_data) if local_app_data else Path.home() / "AppData" / "Local"
    return base / APP_NAME


def config_path() -> Path:
    return config_directory() / "config.json"


def load_config(path: Path | None = None) -> AppConfig:
    target = path or config_path()
    try:
        payload = json.loads(target.read_text(encoding="utf-8"))
        allowed = {field.name for field in fields(AppConfig)}
        clean_payload = {key: value for key, value in payload.items() if key in allowed}
        if "camera_fps" not in clean_payload:
            clean_payload["camera_width"] = 1280
            clean_payload["camera_height"] = 720
            clean_payload["camera_fps"] = 60
        return AppConfig(**clean_payload).sanitize()
    except (OSError, ValueError, TypeError, json.JSONDecodeError):
        return AppConfig()


def save_config(config: AppConfig, path: Path | None = None) -> None:
    target = path or config_path()
    target.parent.mkdir(parents=True, exist_ok=True)
    temporary = target.with_suffix(".tmp")
    temporary.write_text(
        json.dumps(asdict(config.sanitize()), ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    temporary.replace(target)
