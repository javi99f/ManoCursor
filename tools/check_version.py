from __future__ import annotations

import re
import sys
import tomllib
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
sys.path.insert(0, str(SRC))

from manocursor import __version__  # noqa: E402


def main() -> None:
    pyproject = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    project_version = pyproject["project"]["version"]
    version_info = (ROOT / "version_info.txt").read_text(encoding="utf-8")
    product_match = re.search(r"ProductVersion', u'([^']+)'", version_info)
    changelog = (ROOT / "CHANGELOG.md").read_text(encoding="utf-8")
    release_notes = (ROOT / "RELEASE_NOTES.md").read_text(encoding="utf-8")

    observed = {
        "src/manocursor/__init__.py": __version__,
        "pyproject.toml": project_version,
        "version_info.txt": product_match.group(1) if product_match else "<ausente>",
    }
    mismatches = {path: version for path, version in observed.items() if version != __version__}
    if mismatches:
        details = ", ".join(f"{path}={version}" for path, version in mismatches.items())
        raise SystemExit(f"Versiones incoherentes: {details}; esperada {__version__}")
    if f"## {__version__} " not in changelog:
        raise SystemExit(f"CHANGELOG.md no contiene la versión {__version__}")
    if f"ManoCursor {__version__}" not in release_notes:
        raise SystemExit(f"RELEASE_NOTES.md no contiene la versión {__version__}")
    print(f"Versión verificada: {__version__}")


if __name__ == "__main__":
    main()
