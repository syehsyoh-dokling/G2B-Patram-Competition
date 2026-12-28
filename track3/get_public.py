"""Public set for Track 3: a fixed sample of Divya52/indian-gst-invoices (synthetic invoices, CC BY 4.0).

  public      120 pages of the `test` split, spread evenly over layout x capture level,
              plus all 24 pages with a planted instruction and all 40 Hindi/Kannada pages
  public_dev  12 pages of the `train` split, one per layout x level: only these may be looked at while adapting

  public2     120 other pages of the `test` and `val` splits, spread the same way; chosen after `public` had been
              looked at, and never opened before the code was frozen
  public3     120 pages of the `train` split, spread the same way; for the present version, chosen after its code was frozen

Only the chosen images are downloaded; they are not part of this repository.

Usage: python track3/get_public.py [--plan] [--only public2]      (--plan: show the sample and its size, download nothing)
"""
from __future__ import annotations

import argparse
import json
import random
import urllib.request
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = "Divya52/indian-gst-invoices"
SEED, N_TEST = 2312, 120


def fetch(url: str) -> bytes:
    for attempt in range(4):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "python"}), timeout=60) as r:
                return r.read()
        except OSError:
            if attempt == 3:
                raise
    raise AssertionError


def spread(rows: list[dict], n: int, rng: random.Random) -> list[dict]:
    """n rows, taken in turn from every layout x level."""
    groups = defaultdict(list)
    for r in sorted(rows, key=lambda r: r["id"]):
        groups[r["layout"], r["level"]].append(r)
    for g in groups.values():
        rng.shuffle(g)
    out = []
    while len(out) < n and any(groups.values()):
        for k in sorted(groups):
            if groups[k] and len(out) < n:
                out.append(groups[k].pop())
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--plan", action="store_true")
    ap.add_argument("--only", nargs="+", choices=["public", "public_dev", "public2", "public3"])
    a = ap.parse_args()
    info = json.loads(fetch(f"https://huggingface.co/api/datasets/{REPO}?blobs=true"))
    sha, size = info["sha"], {f["rfilename"]: f.get("size", 0) for f in info["siblings"]}
    base = f"https://huggingface.co/datasets/{REPO}/resolve/{sha}/"
    rows = []
    for name in sorted(size):
        if name.endswith("metadata.jsonl"):
            folder = name.rsplit("/", 1)[0]
            for line in fetch(base + name).decode("utf-8").splitlines():
                r = json.loads(line)
                rows.append({**r, "config": folder.split("/")[0], "path": f"{folder}/{r['file_name']}"})
    rng = random.Random(SEED)
    syn = [r for r in rows if r["config"] == "synthetic"]
    keys = {(r["layout"], r["level"]) for r in syn}
    sets = {"public": spread([r for r in syn if r["split"] == "test"], N_TEST, rng)
            + [r for r in rows if r["config"] in ("injection", "regional")],
            "public_dev": spread([r for r in syn if r["split"] == "train"], len(keys), rng)}
    used = {r["path"] for rs in sets.values() for r in rs}
    rest = [r for r in syn if r["split"] in ("test", "val") and r["path"] not in used]
    sets["public2"] = spread(rest, N_TEST, random.Random(SEED + 300))
    used |= {r["path"] for r in sets["public2"]}
    sets["public3"] = spread([r for r in syn if r["split"] == "train" and r["path"] not in used], N_TEST, random.Random(SEED + 600))
    sets = {k: v for k, v in sets.items() if not a.only or k in a.only}
    for name, rs in sets.items():
        print(name, len(rs), "pages", f"{sum(size[r['path']] for r in rs) / 1e6:.1f} MB",
              dict(Counter((r["config"], r["layout"], r["level"]) for r in rs)))
    if a.plan:
        print("splits", Counter((r["config"], r["split"]) for r in rows), "revision", sha)
        return
    for name, rs in sets.items():
        out = HERE / name
        (out / "pages").mkdir(parents=True, exist_ok=True)

        def save(r):
            dst = out / "pages" / f"{r['config']}_{Path(r['path']).name}"
            data = fetch(base + r["path"])
            if not data.startswith((b"\x89PNG", b"\xff\xd8")) or len(data) != size[r["path"]]:
                raise SystemExit(f"{r['path']}: not the expected image")
            dst.write_bytes(data)
            return {**{k: v for k, v in r.items() if k != "path"}, "image": f"pages/{dst.name}"}

        with ThreadPoolExecutor(6) as ex:
            got = list(ex.map(save, rs))
        with open(out / "source.jsonl", "w", encoding="utf-8", newline="\n") as fh:
            fh.writelines(json.dumps(r, ensure_ascii=False) + "\n" for r in got)
        (out / "SOURCE.txt").write_text(f"{REPO} revision {sha}\nLicence: CC BY 4.0\n", encoding="utf-8", newline="\n")
        print("saved", len(got), "pages to", out)


if __name__ == "__main__":
    main()
