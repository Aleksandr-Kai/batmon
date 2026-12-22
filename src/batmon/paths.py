"""Where batmon keeps its files.

Honors the XDG variables: inside Flatpak they point at the app's own
directory, and writes to the usual ~/.local/share would be lost.
"""

import os
from pathlib import Path


def _xdg(variable: str, fallback: str) -> Path:
    return Path(os.environ.get(variable) or Path.home() / fallback) / "batmon"


DATA_DIR = _xdg("XDG_DATA_HOME", ".local/share")
CONFIG_DIR = _xdg("XDG_CONFIG_HOME", ".config")
