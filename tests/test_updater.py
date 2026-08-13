from manocursor.updater import normalize_version, release_from_payload


def payload(tag: str) -> dict:
    return {
        "tag_name": tag,
        "html_url": f"https://github.com/javi99f/ManoCursor/releases/tag/{tag}",
        "assets": [
            {
                "name": "ManoCursor-Windows-x64.zip",
                "browser_download_url": "https://example.test/ManoCursor-Windows-x64.zip",
            }
        ],
    }


def test_version_tags_accept_v_prefix() -> None:
    assert str(normalize_version("v1.2.3")) == "1.2.3"


def test_newer_release_is_reported() -> None:
    update = release_from_payload(payload("v0.2.0"), "0.1.0")
    assert update.available
    assert update.download_url == "https://example.test/ManoCursor-Windows-x64.zip"


def test_same_release_is_current() -> None:
    update = release_from_payload(payload("v0.1.0"), "0.1.0")
    assert not update.available
