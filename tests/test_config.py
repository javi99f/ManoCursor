import json

from manocursor.config import AppConfig, load_config, save_config


def test_config_round_trip(tmp_path) -> None:
    path = tmp_path / "config.json"
    expected = AppConfig(camera_index=2, mirror=False, smoothing=0.5)
    save_config(expected, path)
    loaded = load_config(path)
    assert loaded.camera_index == 2
    assert loaded.mirror is False
    assert loaded.smoothing == 0.5


def test_config_ignores_unknown_keys_and_repairs_region(tmp_path) -> None:
    path = tmp_path / "config.json"
    path.write_text(
        json.dumps(
            {
                "camera_index": 99,
                "region_x_min": 0.5,
                "region_x_max": 0.51,
                "unknown_future_option": True,
            }
        ),
        encoding="utf-8",
    )
    loaded = load_config(path)
    assert loaded.camera_index == 12
    assert (loaded.region_x_min, loaded.region_x_max) == (0.16, 0.84)
