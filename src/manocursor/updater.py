from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Callable
from urllib.request import Request, urlopen

from packaging.version import InvalidVersion, Version

from .config import LATEST_RELEASE_API


@dataclass(frozen=True, slots=True)
class UpdateInfo:
    current_version: str
    latest_version: str
    release_url: str
    download_url: str | None
    available: bool


def normalize_version(value: str) -> Version:
    cleaned = value.strip()
    if cleaned.lower().startswith("v"):
        cleaned = cleaned[1:]
    return Version(cleaned)


def release_from_payload(payload: dict, current_version: str) -> UpdateInfo:
    tag = str(payload.get("tag_name", "")).strip()
    if not tag:
        raise ValueError("La respuesta de GitHub no contiene una versión")
    try:
        latest = normalize_version(tag)
        current = normalize_version(current_version)
    except InvalidVersion as error:
        raise ValueError("GitHub devolvió una versión no válida") from error

    download_url: str | None = None
    preferred_names = ("manocursor-windows-x64.zip", "manocursor.exe")
    assets = payload.get("assets", [])
    for preferred_name in preferred_names:
        for asset in assets:
            if str(asset.get("name", "")).lower() == preferred_name:
                download_url = asset.get("browser_download_url")
                break
        if download_url:
            break

    release_url = str(payload.get("html_url", "")).strip()
    if not release_url:
        raise ValueError("La respuesta de GitHub no contiene el enlace de la release")
    return UpdateInfo(
        current_version=str(current),
        latest_version=str(latest),
        release_url=release_url,
        download_url=download_url,
        available=latest > current,
    )


def check_for_updates(
    current_version: str,
    *,
    timeout: float = 4.0,
    opener: Callable = urlopen,
) -> UpdateInfo:
    request = Request(
        LATEST_RELEASE_API,
        headers={
            "Accept": "application/vnd.github+json",
            "User-Agent": f"ManoCursor/{current_version}",
            "X-GitHub-Api-Version": "2022-11-28",
        },
    )
    with opener(request, timeout=timeout) as response:
        payload = json.loads(response.read().decode("utf-8"))
    return release_from_payload(payload, current_version)
