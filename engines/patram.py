"""Patram as a function: text(prompt, max_tokens) -> answer. Every answer is saved, so a run can be repeated without the model."""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "track2"))
from t2.model import Cache, NotCached, Patram  # noqa: E402,F401


class Text:
    def __init__(self, cache: Path, online: bool = True, base_url: str | None = None, per_minute: int = 60):
        kw = {"base_url": base_url} if base_url else {}
        self.model, self.seconds = Patram(Cache(cache), online=online, per_minute=per_minute, **kw), 0.0

    def __call__(self, prompt: str, max_tokens: int = 300) -> str:
        r = self.model.ask([], prompt, max_tokens, note={"kind": "text"})
        self.seconds += r["seconds"]
        return r["text"]
