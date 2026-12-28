"""The keys of this installation, and nothing from outside its own folder.

A key is an environment variable (for a server), else a file of the same name in suite/data/keys. That folder is never in Git and never in the image.
  PATRAM_API_KEY                                                       the hosted Patram
  AIRWALLEX_CLIENT_ID, AIRWALLEX_API_KEY, AIRWALLEX_BASE_URL           a sandbox of Airwallex, optional
Keys written on the pages of G2B (AI Model, Connections & Keys, Email Integration) are kept with the data of the application and count first.
"""
from __future__ import annotations

import os
from pathlib import Path

FOLDER = Path(__file__).resolve().parents[1] / "suite" / "data" / "keys"


def key(name: str) -> str:
    """The key, or an empty text. Never printed or logged."""
    f = Path(os.environ.get("G2B_KEYS") or FOLDER) / name
    return (os.environ.get(name) or (f.read_text(encoding="utf-8-sig") if f.is_file() else "")).strip()
