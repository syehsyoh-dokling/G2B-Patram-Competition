"""Track 2 on the GPU, two parts. The scores are computed later on a laptop: python track2/compare_open.py <folder>

  same     the open weights get questions that the hosted API answered before (saved in track2/data/cache.jsonl): is the answer the same?
  helpers  two other open models: Param 2 Embedding turns pages and questions into vectors, opus-mt-hi-en translates the Hindi questions

  python kaggle/track2_open_models.py same --out <folder> [--reads 10 --answers 30]     (needs open_weights_server.py)
  python kaggle/track2_open_models.py helpers --out <folder>
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "track2")]
EMBED, EMBED_VERSION = "bharatgenai/Param2-Embedding-1.4B", "cba1c07aa46a054f97e8a9292e73f54c6a769f16"
MT, MT_VERSION = "Helsinki-NLP/opus-mt-hi-en", "a7d96a16729f812578bd55e7366147beda625d86"


def texts() -> tuple[dict, dict]:
    """Pages as Patram read them (Markdown + elements, with the title of the document) and all questions, English and Hindi."""
    import run_track2 as r2
    from t2 import reading
    from t2.library import Library
    from t2.model import Cache, Patram

    cache = Cache(r2.DATA / "cache.jsonl")
    docs, test = r2.load("test")
    lib = Library(docs, r2.DATA / "pages", Patram(cache, online=False), cache, online=False)
    pages = {p: f"{lib.cards[lib.doc_of[p]]['title'] or ''} {reading.plain('md+el', lib.read('md+el', p))}" for p in lib.pages}
    qs = {q["id"]: q["question"] for q in test + r2.load("dev")[1]}
    return pages, qs | {q["id"]: q["question"] for q in json.loads((r2.DATA / "hindi.json").read_text(encoding="utf-8"))}


def same(out: Path, url: str, n_reads: int, n_answers: int, hours: float) -> None:
    from run_track2 import DATA
    from t2.model import Cache, Patram

    rows = [r for r in Cache(DATA / "cache.jsonl").rows.values() if "prompt" in r]
    kind = lambda r: (r.get("note") or {}).get("kind")
    reads = [r for r in rows if kind(r) == "read" and r["note"].get("how") == "md" and not r["images"][0][1]]
    answers = [r for r in rows if kind(r) == "answer" and not r["images"]]
    pick = lambda xs, n: sorted(xs, key=lambda r: r["key"])[:n]  # the key is a hash, so this is a fixed random choice
    model, end = Patram(Cache(out / "same_reads.jsonl"), base_url=url, per_minute=600), time.time() + 3600 * hours
    with (out / "same.jsonl").open("w", encoding="utf-8", newline="\n") as f:
        for r in pick(reads, n_reads) + pick(answers, n_answers):
            if time.time() > end:
                print("time is up", flush=True)
                break
            limit = 4096 if kind(r) == "read" else 1536
            x = model.ask([DATA / "pages" / f"{p}.jpg" for p, _ in r["images"]], r["prompt"], limit)
            f.write(json.dumps(dict(key=r["key"], kind=kind(r), note=r["note"], hosted=r["text"], open=x["text"], seconds=x["seconds"]), ensure_ascii=False) + "\n")
            f.flush()
            print(kind(r), r["key"], "same" if x["text"].strip() == r["text"].strip() else "differs", x["seconds"], "s", flush=True)


def helpers(out: Path) -> None:
    import numpy as np
    import torch
    from transformers import AutoModel, AutoModelForSeq2SeqLM, AutoTokenizer

    pages, qs = texts()
    tok = AutoTokenizer.from_pretrained(MT, revision=MT_VERSION)
    mt = AutoModelForSeq2SeqLM.from_pretrained(MT, revision=MT_VERSION).to("cuda").eval()
    hindi = {i: q for i, q in qs.items() if any("\u0900" <= c <= "\u097f" for c in q)}
    done = {}
    for i, q in hindi.items():
        with torch.inference_mode():
            y = mt.generate(**tok(q, return_tensors="pt").to("cuda"), num_beams=5, max_new_tokens=120)
        done[i] = tok.decode(y[0], skip_special_tokens=True)
    (out / "translations.json").write_text(json.dumps(done, ensure_ascii=False, indent=1), encoding="utf-8", newline="\n")
    print("translated", len(done), flush=True)
    del mt
    torch.cuda.empty_cache()
    tok = AutoTokenizer.from_pretrained(EMBED, revision=EMBED_VERSION, trust_remote_code=True)
    model = AutoModel.from_pretrained(EMBED, revision=EMBED_VERSION, trust_remote_code=True, torch_dtype=torch.float16).to("cuda").eval()
    vec = lambda xs, **k: np.concatenate([np.asarray(torch.as_tensor(model.encode(xs[i:i + 4], tok, **k)).float().cpu()) for i in range(0, len(xs), 4)])
    with torch.inference_mode():
        p, q = vec(list(pages.values())), vec(list(qs.values()), instruction="Retrieve text based on user query.")
    if not (np.isfinite(p).all() and np.isfinite(q).all()):
        raise SystemExit("the vectors hold values that are no numbers (float16)")
    np.savez_compressed(out / "vectors.npz", pages=p, questions=q, page_ids=list(pages), question_ids=list(qs))
    print("vectors", p.shape, q.shape, flush=True)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("part", choices=["same", "helpers", "check"])
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--base-url", default="http://127.0.0.1:8377/v1")
    ap.add_argument("--reads", type=int, default=10)
    ap.add_argument("--answers", type=int, default=30)
    ap.add_argument("--max-hours", type=float, default=1)
    a = ap.parse_args()
    a.out.mkdir(parents=True, exist_ok=True)
    if a.part == "same":
        same(a.out, a.base_url, a.reads, a.answers, a.max_hours)
    elif a.part == "helpers":
        helpers(a.out)
    else:
        print("pages and questions:", *map(len, texts()))
