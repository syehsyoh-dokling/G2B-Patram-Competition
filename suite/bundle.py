"""Two bundles of G2B. They are never mixed: the public one has no key and no company data, the one for the server is private.

  python suite/bundle.py --github FOLDER                          the files for the public repository, checked for keys and personal data
  python suite/bundle.py --server FILE.tar.gz --data suite/data/hosted     program, data and keys for your own server. PRIVATE: never put it on GitHub

Which files are public is written in .gitignore. The program for the server leaves out the test pictures that only the measurements need.
"""
from __future__ import annotations

import argparse
import os
import re
import shutil
import sqlite3
import subprocess
import sys
import tarfile
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from patram_orch.keys import FOLDER as KEYS  # noqa: E402
from suite import placement  # noqa: E402

RUNS = re.compile(r"(patram_orch|engines|suite|track[1-4])/.*|requirements\.txt|README\.md|LICENSE")  # what the application itself needs
TESTS = re.compile(r"/pdf/|^track1/dispatch/(?!pack/)[^/]+/(pages|photos)/|^track1/dispatch/(results|runs2?|six|hidden)/|^suite/(flow|whole)/|^suite/archive_cases/|^suite/(order|freight|chunk)_cases/.*\.(jpg|png)$|^track2/(fresh|benchmark|results|data/pages)|^track3/(discounts|public|fresh)|^track4/(hindi|results)|/tests/")
SECRET = [rb"\b(?:sk-|hf_|KGAT_|ghp_|AKIA)[A-Za-z0-9_\-]{16,}", rb"-----BEGIN [A-Z ]*PRIVATE KEY", rb"[\w.+-]+@(?:gmail|yahoo|outlook|hotmail)\.com", rb"[A-Z]:(?:\\\\?|/)Users(?:\\\\?|/)\w+"]


def public() -> list[str]:
    """Every file that .gitignore lets through."""
    with tempfile.TemporaryDirectory() as t:
        git = ["git", f"--git-dir={t}/g", f"--work-tree={ROOT}", "-c", "core.quotepath=off"]
        subprocess.run([*git, "init", "-q"], cwd=ROOT, check=True)
        got = subprocess.run([*git, "ls-files", "-o", "--exclude-standard", "-z"], cwd=ROOT, check=True, capture_output=True).stdout.decode()
    return sorted(x for x in got.split("\0") if x and (ROOT / x).is_file())


def shown() -> set[str]:
    """The pictures behind the page of the test results. The server needs these, whatever set they come from."""
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as t:
        os.environ.update(SUITE_DATA=t, SUITE_MODULES="{}", SUITE_TOKEN="", SUITE_MODE="demo")
        from suite.modules import ui
        return {p.resolve().relative_to(ROOT).as_posix() for pages in (*ui.tested().values(), *ui.simulated().values()) for p in pages}


def found(files: list[str]) -> list[str]:
    """Keys of this installation, texts that look like a key, private addresses and paths of this computer. Only the file and the kind, never the value."""
    mine = [v for f in (KEYS.iterdir() if KEYS.is_dir() else ()) if (v := f.read_bytes().strip()) and len(v) > 15 and not v.startswith(b"http")]
    out = []
    for f in files:
        b = (ROOT / f).read_bytes()
        out += [f"{f}: a key of this installation"] * any(v in b for v in mine)
        if Path(f).suffix.lower() not in (".jpg", ".png", ".pdf", ".apk", ".webm", ".woff2"):
            out += [f"{f}: looks like {what}" for what, r in zip(("a key", "a private key", "a private e-mail", "a path of a computer"), SECRET) if re.search(r, b)]
    return out


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--github", metavar="FOLDER")
    ap.add_argument("--server", metavar="FILE.tar.gz")
    ap.add_argument("--data", help="data folder that goes to the server; without it the server starts empty")
    ap.add_argument("--check", action="store_true", help="only look for keys and personal data in the public files")
    a = ap.parse_args()
    files = public()
    if a.check or a.github:
        bad = found(files)
        print(f"{len(files)} public files, {sum((ROOT / f).stat().st_size for f in files) / 1e6:.0f} MB; {len(bad)} found", *bad, sep="\n  ")
        if bad:
            raise SystemExit(1)
    if a.github:
        out = Path(a.github).resolve()
        if out.is_relative_to(ROOT) or out.exists() and any(out.iterdir()):
            raise SystemExit("--github needs a new or empty folder outside this project")
        for f in files:
            (out / f).parent.mkdir(parents=True, exist_ok=True)
            try:
                if Path(f).suffix.lower() not in (".jpg", ".png", ".pdf"):
                    raise OSError
                os.link(ROOT / f, out / f)  # pictures take no second place on the same disk
            except OSError:
                shutil.copyfile(ROOT / f, out / f)
        print("written:", out)
    if a.server:
        out = Path(a.server).resolve()
        if out.is_relative_to(ROOT):
            raise SystemExit("write the private bundle outside this project")
        data = Path(a.data).resolve() if a.data else None
        if data:
            placement.moved(data)  # writes down where the data stands now, so that the server can change the paths
        need = shown()
        run = [f for f in files if f in need or RUNS.fullmatch(f) and not TESTS.search(f)]
        if lost := need - set(run):
            raise SystemExit(f"{len(lost)} pictures of the page of the results are not public or not there, such as {min(lost)}")
        with tarfile.open(out, "w:gz", compresslevel=6) as t, tempfile.TemporaryDirectory() as tmp:
            for f in run:
                t.add(ROOT / f, f"g2b/{f}")
            for f in KEYS.iterdir() if KEYS.is_dir() else ():
                t.add(f, f"g2b/suite/data/keys/{f.name}")
            for p in sorted(data.rglob("*")) if data else ():
                name = f"g2b/suite/data/server/{p.relative_to(data).as_posix()}"
                if p.suffix == ".db":  # a whole copy, also while the application is running
                    copy = Path(tmp) / "copy.db"
                    copy.unlink(missing_ok=True)
                    old, new = sqlite3.connect(f"file:{p.as_posix()}?mode=ro", uri=True), sqlite3.connect(copy)
                    old.backup(new)
                    old.close(), new.close()
                    t.add(copy, name)
                elif p.is_dir():  # also the empty ones: a watched folder may be empty
                    t.add(p, name, recursive=False)
                elif p.is_file() and not p.name.endswith(("-wal", "-shm", "-journal", ".part")):
                    t.add(p, name)
        print(f"written: {out}, {out.stat().st_size / 1e6:.0f} MB, {len(run)} files of the program{', with data and keys. PRIVATE' if data else ' and keys. PRIVATE'}")


if __name__ == "__main__":
    main()
