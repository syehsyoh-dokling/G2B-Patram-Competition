"""Folders as a way in: papers and pictures that a phone, a person or a cloud drive puts into a folder on this computer.

Google Drive, OneDrive or Dropbox keep such a folder the same on the computer and in the cloud, so no password of a cloud account is needed here.
Files are only read: nothing is moved, renamed or deleted. A file that is still being copied is left for the next look.
"""
from __future__ import annotations

import hashlib
import io
import re
import time
from datetime import datetime
from pathlib import Path

PAPERS = {".jpg", ".jpeg", ".png", ".webp", ".pdf"}
PICTURES = {".jpg", ".jpeg", ".png", ".webp"}
FILMS = {".mp4", ".webm", ".avi", ".mkv", ".mov", ".dav", ".ts"}
QUIET = 3.0  # seconds without a change, then a file is complete
STAMP = re.compile(r"(?<!\d)(20\d\d)[-_.]?([01]\d)[-_.]?([0-3]\d)[ T_.-]*([0-2]\d)[-_.:h]?([0-5]\d)(?:[-_.:m]?([0-5]\d))?")


class FolderError(RuntimeError):
    """Its text is shown to the person."""


def opened(path: str) -> Path:
    p = Path(path.strip())
    if not p.is_absolute() or not p.is_dir():
        raise FolderError("This folder is not on the computer where G2B runs. Write its whole path, for example D:\\Drive\\Papers")
    return p


def natural(p: Path) -> list:
    return [int(x) if x.isdigit() else x.lower() for x in re.split(r"(\d+)", p.name)]


def files(folder: Path, endings: set[str]) -> list[Path]:
    return sorted((p for p in folder.iterdir() if p.is_file() and p.suffix.lower() in endings and not p.name.startswith((".", "~"))), key=natural)


def complete(paths: list[Path]) -> bool:
    now = time.time()
    return all(now - max(p.stat().st_mtime, p.stat().st_ctime) > QUIET for p in paths)


def mark(paths: list[Path]) -> str:
    """Another name, size or time is another file."""
    return hashlib.sha256("|".join(f"{p.name}:{p.stat().st_size}:{p.stat().st_mtime_ns}" for p in paths).encode()).hexdigest()[:24]


def sets(folder: Path, seen) -> tuple[list[tuple[str, list[str], list[Path]]], bool]:
    """seen(key) -> bool. -> [(name, keys, files)], and whether something is still being copied.
    One folder inside for each truck; files that lie loose belong together."""
    out, busy = [], False
    for sub in sorted((p for p in folder.iterdir() if p.is_dir() and not p.name.startswith(".")), key=natural):
        inside = files(sub, PAPERS)
        if inside and not seen(key := f"dir:{sub.name}:{mark(inside)}"):
            if complete(inside):
                out.append((sub.name, [key], inside))
            else:
                busy = True
    loose = [(f"file:{mark([p])}", p) for p in files(folder, PAPERS)]
    loose = [(k, p) for k, p in loose if not seen(k)]
    if loose and complete([p for _, p in loose]):
        out.append(("", [k for k, _ in loose], [p for _, p in loose]))
    elif loose:
        busy = True
    return out, busy


def taken_at(name: str, data: bytes, changed: float) -> tuple[datetime, str]:
    """When a picture was taken, and how we know: "camera" (written into the picture), "name" (in the file name) or "file" (the time of the file)."""
    from PIL import Image

    try:
        exif = Image.open(io.BytesIO(data)).getexif()
        text = exif.get_ifd(0x8769).get(0x9003) or exif.get(0x0132)
        if text:
            return datetime.strptime(str(text).strip("\x00 ")[:19], "%Y:%m:%d %H:%M:%S"), "camera"
    except Exception:  # a film, or a picture without this note
        pass
    m = STAMP.search(name)
    if m:
        try:
            return datetime(*(int(x or 0) for x in m.groups())), "name"
        except ValueError:
            pass
    return datetime.fromtimestamp(changed).replace(microsecond=0), "file"
