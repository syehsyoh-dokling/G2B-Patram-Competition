"""Speed, memory, accuracy and cost of Patram 1.5 on a stated GPU: FP16 against 8-bit and 4-bit (bitsandbytes).

On Kaggle (GPU T4 x2, internet on, secret HF_TOKEN attached), from the repository root:

  pip install -q -r requirements.txt bitsandbytes
  python track3/get_public.py && python track3/convert_public.py     # the public bills (CC BY 4.0)
  python track4/bench_gpu.py --max-hours 3

Each precision runs in its own process (so its memory is really free afterwards) on the same bills, with the same
questions and checks as the app (bills.py). Every finished page is written to results/bench_pages_<label>.jsonl at
once; a second start continues there. results/bench_<gpu>.json holds the tables.

  --batch 4              also measure throughput with the first two questions of 4 bills at a time
  --server URL           measure a running server (vLLM) instead: --server http://localhost:8000/v1 --concurrency 8 --label vllm-fp16
  --fake                 test of this script without a model: saved answers, invented times; writes to results/fake/
  --report               print the tables of an earlier run again

The first page is read once before the clock starts (warm-up). On that page the script also checks that Patram ends its
answer by itself; if it runs into the length limit instead, this precision stops at once.
"""
from __future__ import annotations

import argparse
import json
import math
import os
import re
import subprocess
import sys
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import bills as B  # noqa: E402
import engine as E  # noqa: E402
import readers  # noqa: E402
import run_track4 as R  # noqa: E402

# On-demand price of one GPU per hour, without tax. All pages checked on 23 Dec 2026.
PRICES = {
    "T4": [("E2E Networks, India", 30.0, "INR", "https://www.e2enetworks.com/pricing.md")],
    "L4": [("E2E Networks, India", 49.0, "INR", "https://www.e2enetworks.com/pricing.md")],
    "A30": [("E2E Networks, India", 90.0, "INR", "https://www.e2enetworks.com/pricing.md")],
    "A10G": [("AWS g5.xlarge, Mumbai (from a price-tracking site, not from AWS)", 1.208, "USD", "https://www.doit.com/compute/spot/ap-south-1/g5.xlarge")],
}
PRECISIONS = ["fp16", "int8", "nf4"]
GPUS_NEEDED = {"fp16": 2, "int8": 1, "nf4": 1}  # T4 with 16 GB: the FP16 weights alone are 15.5 GB
KEEP = re.compile(r"^(lm_head|vision.*|visual.*|image.*|siglip.*|connector.*|merger|mm_.*|multi_modal.*|.*projector)$", re.I)


class Reply(str):
    """An answer plus its number of tokens and whether Patram ended it by itself."""
    tokens: int = 0
    stopped: bool = True


def reply(text: str, tokens: int, stopped: bool) -> Reply:
    r = Reply(text)
    r.tokens, r.stopped = tokens, stopped
    return r


def modules_to_keep(weight_names) -> list[str]:
    """Parts that stay in FP16: the image encoder, its connector and the output layer. Only the language model is quantised."""
    return sorted({part for n in weight_names for part in n.split(".") if KEEP.match(part)} | {"lm_head"})


class HF:
    """Transformers. many([(picture, prompt, limit), ...]) answers several pages in one pass."""

    def __init__(self, precision: str):
        import torch
        from transformers import AutoModelForImageTextToText, AutoProcessor, BitsAndBytesConfig

        model_id, revision, stops = E.hf_constants()
        self.torch, self.info = torch, {"precision": precision}
        kw = {"device_map": "auto"}
        if precision != "fp16":
            from huggingface_hub import hf_hub_download

            index = hf_hub_download(model_id, "model.safetensors.index.json", revision=revision)
            keep = modules_to_keep(json.loads(Path(index).read_text(encoding="utf-8"))["weight_map"])
            self.info["kept_in_fp16"] = keep
            kw = {"device_map": {"": 0}, "quantization_config": BitsAndBytesConfig(load_in_8bit=True, llm_int8_skip_modules=keep) if precision == "int8"
                  else BitsAndBytesConfig(load_in_4bit=True, bnb_4bit_quant_type="nf4", bnb_4bit_use_double_quant=True,
                                          bnb_4bit_compute_dtype=torch.float16, llm_int8_skip_modules=keep)}
        self.processor = AutoProcessor.from_pretrained(model_id, revision=revision, trust_remote_code=True)
        t = time.time()
        self.model = AutoModelForImageTextToText.from_pretrained(model_id, revision=revision, trust_remote_code=True, torch_dtype=torch.float16, **kw).eval()
        kinds: dict = {}
        for m in self.model.modules():
            if "Linear" in type(m).__name__:
                kinds[type(m).__name__] = kinds.get(type(m).__name__, 0) + 1
        if precision != "fp16" and not any("bit" in k for k in kinds):
            raise RuntimeError(f"no layer was quantised: {kinds}")
        self.info.update(load_seconds=round(time.time() - t, 1), linear_layers=kinds, weights_gb=round(self.model.get_memory_footprint() / 1e9, 2))
        tok = self.processor.tokenizer
        tok.padding_side = "left"  # needed when several prompts of different length are answered together
        self.stop_ids = [tok.convert_tokens_to_ids(x) for x in stops]
        if None in self.stop_ids or len(set(self.stop_ids)) < len(stops):
            raise RuntimeError(f"stop tokens {stops} not found")
        self.pad = tok.pad_token_id if tok.pad_token_id is not None else self.stop_ids[-1]

    def many(self, jobs) -> list[Reply]:
        from PIL import Image

        chats = [[{"role": "user", "content": [{"type": "image", "image": Image.open(p).convert("RGB")}, {"type": "text", "text": q}]}] for p, q, _ in jobs]
        one = len(chats) == 1
        inputs = self.processor.apply_chat_template(chats[0] if one else chats, add_generation_prompt=True, tokenize=True, return_dict=True,
                                                    return_tensors="pt", **({} if one else {"padding": True})).to(self.model.device)
        limit = max(n for _, _, n in jobs)
        with self.torch.inference_mode():
            out = self.model.generate(**inputs, max_new_tokens=limit, do_sample=False, eos_token_id=self.stop_ids, pad_token_id=self.pad)
        res = []
        for row in out[:, inputs["input_ids"].shape[-1]:].tolist():
            end = next((i for i, x in enumerate(row) if x in self.stop_ids), None)
            res.append(reply(self.processor.decode(row[:end], skip_special_tokens=True), len(row) if end is None else end + 1, end is not None))
        return res

    def reset_peak(self) -> None:
        for i in range(self.torch.cuda.device_count()):
            self.torch.cuda.reset_peak_memory_stats(i)

    def peak(self) -> dict:
        c = self.torch.cuda
        used = [round(c.max_memory_allocated(i) / 2**30, 2) for i in range(c.device_count())]
        held = [round(c.max_memory_reserved(i) / 2**30, 2) for i in range(c.device_count())]
        return {"gpu": c.get_device_name(0), "gpus_used": sum(x > 0.5 for x in used), "peak_allocated_gib": used, "peak_reserved_gib": held}

    def out_of_memory(self, exc) -> bool:
        hit = isinstance(exc, self.torch.cuda.OutOfMemoryError)
        if hit:
            self.torch.cuda.empty_cache()
        return hit


class Server:
    """A running OpenAI-compatible server. Token counts are not known here, so the stop check looks at the length of the text."""

    def __init__(self, url: str, label: str):
        self.generate, self.info = E.openai_reader(url), {"precision": label, "server": True}

    def many(self, jobs) -> list[Reply]:
        out = []
        for p, q, n in jobs:
            text = self.generate(p, q, n)
            out.append(reply(text, 0, text.rstrip().endswith(("}", "]", "`", '"'))))
        return out

    def reset_peak(self) -> None: ...

    def peak(self) -> dict:
        return {"gpu": None, "gpus_used": None}

    def out_of_memory(self, exc) -> bool:
        return False


class Fake:
    """Replays saved answers with a short wait. Tests the script; its numbers mean nothing."""

    def __init__(self, precision: str, answers: Path, never_stops: bool = False):
        self.saved = readers.load_answers(answers)
        self.info, self.never_stops, self.wait = {"precision": precision, "FAKE": True}, never_stops, {"fp16": 0.004, "int8": 0.006}.get(precision, 0.003)
        self.wrong = precision == "nf4"  # so that the comparison has something to find

    def many(self, jobs) -> list[Reply]:
        time.sleep(self.wait * (1 + 0.3 * (len(jobs) - 1)))
        out = []
        for (page, box), q, n in jobs:
            text = self.saved.get(readers._key(readers.digest(page), q, box), {"text": "{}"})["text"]
            text = text.replace('"grand_total": 1', '"grand_total": 7') if self.wrong else text
            out.append(reply(text, n if self.never_stops else len(text) // 3, not self.never_stops))
        return out

    def reset_peak(self) -> None: ...

    def peak(self) -> dict:
        return {"gpu": "FAKE T4", "gpus_used": GPUS_NEEDED.get(self.info["precision"], 1), "peak_allocated_gib": [1.0]}

    def out_of_memory(self, exc) -> bool:
        return False


def job(model, page, prompt, box, folder, limit):
    return ((page, box) if isinstance(model, Fake) else readers.prepared(page, box, folder), prompt, limit)


def limit_of(k: str) -> int:
    return next(n for s, n in B.TOKENS.items() if k.startswith(s))


def read_page(model, page: Path, given: dict | None = None) -> tuple[dict, dict]:
    """(bill, {"sec", "tokens", "calls", "cut"}) for one bill; `given`: answers that a batch already has."""
    log = {"sec": {}, "tokens": {}, "cut": []}

    def ask(k, prompt, box=None):
        if given and k in given:
            r = given[k]
        else:
            t = time.perf_counter()
            with tempfile.TemporaryDirectory() as d:
                r = model.many([job(model, page, prompt, box, d, limit_of(k))])[0]
            log["sec"][k] = time.perf_counter() - t
        log["tokens"][k] = r.tokens
        if not r.stopped:
            log["cut"].append(k)
        return str(r)

    return B.check_lines(ask, B.read_bill(ask, E.CHECK_DATE)), log


def choose(folder: Path, n: int) -> list[dict]:
    """n bills, taken in turn from every layout x picture quality, so each kind is in the sample."""
    cases = [json.loads(x) for x in (folder / "cases.jsonl").read_text(encoding="utf-8").splitlines() if x.strip()]
    groups: dict = {}
    for c in cases:
        groups.setdefault((c.get("layout"), c.get("level") or c.get("condition")), []).append({**c, "path": folder / c["image"]})
    out: list = []
    while len(out) < n and any(groups.values()):
        for k in sorted(groups, key=str):
            if groups[k] and len(out) < n:
                out.append(groups[k].pop(0))
    return out


def rows_of(path: Path) -> list[dict]:
    return [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines() if x.strip()] if path.exists() else []


def run_one(model, label: str, cases: list[dict], out: Path, deadline: float, batch: int, concurrency: int = 1) -> None:
    """All bills with one model; pages one by one, then (optional) in batches."""
    path = out / f"bench_pages_{label}.jsonl"
    done = {(r["mode"], r["case_id"]) for r in rows_of(path) if "case_id" in r}
    fh = open(path, "a", encoding="utf-8", newline="\n")

    def write(row):
        fh.write(json.dumps(row, ensure_ascii=False) + "\n")
        fh.flush()

    _, log = read_page(model, cases[0]["path"])  # warm-up, not counted
    if "read" in log["cut"]:
        write({"mode": "info", **model.info, "error": "Patram did not stop after its answer; not measured"})
        sys.exit(f"[{label}] Patram does not stop after its answer (page 1 ran to {B.TOKENS['read']} tokens). Stopped to save GPU hours.")
    model.reset_peak()

    def scored(c, bill, log, mode, sec):
        fields = R.score_page(R.gold_of(c), bill["fields"])
        return {"mode": mode, "case_id": c["case_id"], "sec": round(sec, 4), "parts": {k: round(v, 4) for k, v in log["sec"].items()},
                "tokens": log["tokens"], "cut": log["cut"], "fields": [{k: f[k] for k in ("field", "right", "ok", "value")} for f in fields]}

    def single(c):
        if time.time() > deadline or ("single", c["case_id"]) in done:
            return
        t = time.perf_counter()
        bill, log = read_page(model, c["path"])
        write(scored(c, bill, log, "single", time.perf_counter() - t))
        print(f"[{label}] {c['case_id']} {time.perf_counter() - t:.1f}s", flush=True)

    t = time.perf_counter()
    if concurrency > 1:
        with ThreadPoolExecutor(concurrency) as ex:
            list(ex.map(single, cases))
        if not done and time.time() < deadline:  # only a run without a break gives a fair total
            write({"mode": "wall", "of": "single", "pages": len(cases), "sec": time.perf_counter() - t, "concurrency": concurrency})
    else:
        for c in cases:
            single(c)
    write({"mode": "info", **model.info, **model.peak()})

    size, i = batch, 0
    todo = [c for c in cases if (f"batch{batch}", c["case_id"]) not in done]
    while batch > 1 and i < len(todo) and time.time() < deadline:
        part = todo[i:i + size]
        t = time.perf_counter()
        try:
            with tempfile.TemporaryDirectory() as d:
                got = [{} for _ in part]
                for k, prompt, box in (("read", B.READ_PROMPT, None), ("head", B.HEAD_PROMPT, E.HEADER_BOX)):
                    jobs = []
                    for j, c in enumerate(part):
                        sub = Path(d) / f"{k}{j}"
                        sub.mkdir()
                        jobs.append(job(model, c["path"], prompt, box, str(sub), limit_of(k)))
                    for g, r in zip(got, model.many(jobs)):
                        g[k] = r
            res = [read_page(model, c["path"], g) for c, g in zip(part, got)]
        except Exception as exc:
            if not model.out_of_memory(exc) or size == 1:
                raise
            size = max(1, size // 2)
            print(f"[{label}] out of memory, batch is now {size}", flush=True)
            continue
        sec = (time.perf_counter() - t) / len(part)
        for c, (bill, log) in zip(part, res):
            write({**scored(c, bill, log, f"batch{batch}", sec), "batch": len(part)})
        i += len(part)
        print(f"[{label}] batch {i}/{len(todo)} {sec:.1f}s per page", flush=True)
    if batch > 1:
        write({"mode": "info", **model.info, **model.peak(), "after": f"batch{batch}"})
    fh.close()


def quantile(xs: list[float], q: float) -> float:
    return sorted(xs)[max(0, math.ceil(q * len(xs)) - 1)]


def gpu_key(name: str | None) -> str | None:
    return next((k for k in ("A10G", "A30", "L4", "T4") if name and re.search(rf"(^|[^A-Z0-9]){k}($|[^A-Z0-9])", name.upper())), None)


def cost(sec_per_page: float, gpus: int, gpu: str | None) -> list[dict]:
    """Price of 1,000 pages on the GPU that was measured. `busy` = share of the rented time in which it reads bills."""
    return [{"provider": p, "price_per_gpu_hour": x, "currency": cur, "source": url,
             **{f"per_1000_pages_busy_{int(100 * b)}": round(x * gpus * sec_per_page * 1000 / 3600 / b, 2) for b in (1.0, 0.25)}}
            for p, x, cur, url in PRICES.get(gpu or "", [])]


def report(out: Path) -> dict:
    res, by = {}, {}
    for path in sorted(out.glob("bench_pages_*.jsonl")):
        label, rows = path.stem.removeprefix("bench_pages_"), rows_of(path)
        info = {k: v for r in rows if r["mode"] == "info" for k, v in r.items() if k not in ("mode", "after")}
        for mode in dict.fromkeys(r["mode"] for r in rows if "case_id" in r):
            rs = [r for r in rows if r["mode"] == mode]
            secs = [r["sec"] for r in rs]
            wall = next((r for r in rows if r["mode"] == "wall" and r["of"] == mode), None)
            per_page = wall["sec"] / wall["pages"] if wall else sum(secs) / len(secs)
            m = R.summary([r["fields"] for r in rs])
            s = {**info, "mode": mode, "pages": len(rs), "seconds_per_page": per_page, "pages_per_minute": 60 / per_page,
                 "tokens_per_page": sum(sum(r["tokens"].values()) for r in rs) / len(rs), "calls_per_page": sum(len(r["tokens"]) for r in rs) / len(rs),
                 "answers_cut_off": sum(len(r["cut"]) for r in rs), "right": m["right"], "accepted": m["accepted"], "silent": m["silent"],
                 "silent_count": m["silent_count"], "silent_95": m["silent_95"], "touch": m["touch"],
                 "cost": [] if info.get("server") else cost(per_page, info.get("gpus_used") or 1, gpu_key(info.get("gpu")))}
            if mode == "single":  # in a batch every bill waits for the whole batch
                s.update(p50=quantile(secs, 0.5), p95=quantile(secs, 0.95))
            res[f"{label}/{mode}"] = s
            by[f"{label}/{mode}"] = {r["case_id"]: r["fields"] for r in rs}
        if info.get("error"):
            res[label] = info
    base = by.get("fp16/single")
    for k, pages in by.items():
        both = [i for i in pages if base and i in base]
        if both and k != "fp16/single":
            pairs = [[{"a": x["right"], "b": y["right"]} for x, y in zip(base[i], pages[i])] for i in both]
            d = lambda p: (sum(r["b"] - r["a"] for r in p), len(p))
            res[k]["right_minus_fp16"] = sum(d(p)[0] for p in pairs) / sum(d(p)[1] for p in pairs)
            res[k]["right_minus_fp16_95"] = R.interval(pairs, d)
    return res


def show(res: dict) -> None:
    p = R.pct
    if any(s.get("FAKE") for s in res.values()):
        print("\nFAKE MODEL: these numbers only test the script. They say nothing about Patram or a GPU.")
    print(f"\n{'run':<18}{'pages':>6}{'right':>8}{'silent':>8}{'touch':>7}{'s/page':>8}{'pages/min':>11}{'p50 s':>8}{'p95 s':>8}{'tokens':>8}{'cut':>5}  peak GiB / GPUs")
    for k, s in res.items():
        if s.get("error"):
            print(f"{k:<18}{s['error']}")
            continue
        print(f"{k:<18}{s['pages']:>6}{p(s['right']):>8}{p(s['silent']):>8}{s['touch']:>7.2f}{s['seconds_per_page']:>8.2f}{s['pages_per_minute']:>11.2f}"
              f"{s.get('p50', float('nan')):>8.2f}{s.get('p95', float('nan')):>8.2f}{s['tokens_per_page']:>8.0f}{s['answers_cut_off']:>5}  {s.get('peak_allocated_gib', '-')} / {s.get('gpus_used', '-')} x {s.get('gpu', '-')}")
    for k, s in res.items():
        if "right_minus_fp16" in s:
            lo, hi = s["right_minus_fp16_95"]
            print(f"{k}: right fields compared with fp16 on the same pages {100 * s['right_minus_fp16']:+.1f} points (95% {100 * lo:+.1f} to {100 * hi:+.1f})")
        for c in s.get("cost", []):
            print(f"{k}: 1,000 pages cost {c['per_1000_pages_busy_100']:.2f} {c['currency']} if the GPU is always busy, {c['per_1000_pages_busy_25']:.2f} if it is busy a quarter "
                  f"of the time ({c['provider']}, {c['price_per_gpu_hour']:g} {c['currency']} per GPU hour, before tax)")


def token_from_kaggle() -> None:
    if not os.environ.get("HF_TOKEN"):
        try:
            from kaggle_secrets import UserSecretsClient

            os.environ["HF_TOKEN"] = UserSecretsClient().get_secret("HF_TOKEN")  # never printed
        except Exception:
            print("HF_TOKEN is not set; loading works only if the model is already on this computer", flush=True)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--pages", default=str(E.ROOT / "track3" / "public"), help="folder with cases.jsonl and the pictures")
    ap.add_argument("--n", type=int, default=36, help="number of bills (at least 30 for the write-up)")
    ap.add_argument("--precisions", nargs="+", choices=PRECISIONS, default=PRECISIONS)
    ap.add_argument("--batch", type=int, default=0)
    ap.add_argument("--max-hours", type=float, default=3, help="for everything together; no new page starts after it")
    ap.add_argument("--server")
    ap.add_argument("--concurrency", type=int, default=8)
    ap.add_argument("--label", default="server")
    ap.add_argument("--fake", action="store_true")
    ap.add_argument("--fake-never-stops", action="store_true")
    ap.add_argument("--report", action="store_true")
    ap.add_argument("--out", default=None)
    ap.add_argument("--one", choices=PRECISIONS, help=argparse.SUPPRESS)
    ap.add_argument("--deadline", type=float, help=argparse.SUPPRESS)
    a = ap.parse_args()
    out = Path(a.out) if a.out else HERE / "results" / ("fake" if a.fake else "")
    out.mkdir(parents=True, exist_ok=True)
    deadline = a.deadline or time.time() + 3600 * a.max_hours
    if not a.report:
        cases = choose(Path(a.pages), a.n)
        if a.server:
            run_one(Server(a.server, a.label), a.label, cases, out, deadline, 0, a.concurrency)
        elif a.one:
            model = Fake(a.one, HERE / "answers" / f"{Path(a.pages).name}.jsonl", a.fake_never_stops) if a.fake else HF(a.one)
            run_one(model, a.one, cases, out, deadline, a.batch)
            return
        else:
            if not a.fake:
                token_from_kaggle()
            print(f"{len(cases)} bills, {', '.join(a.precisions)}; no new page after {a.max_hours:g} hours", flush=True)
            for i, prec in enumerate(a.precisions):
                # Each precision gets an equal part of the time that is left, so a slow one cannot use it all.
                end = time.time() + (deadline - time.time()) / (len(a.precisions) - i)
                cmd = [sys.executable, __file__, "--one", prec, "--deadline", str(end), "--pages", a.pages, "--n", str(a.n), "--batch", str(a.batch), "--out", str(out)]
                r = subprocess.run(cmd + ["--fake"] * a.fake + ["--fake-never-stops"] * a.fake_never_stops)
                if r.returncode:
                    print(f"[{prec}] ended with an error; the next one still runs", flush=True)
    res = report(out)
    if not res:
        sys.exit("nothing was measured")
    show(res)
    gpu = gpu_key(next((s["gpu"] for s in res.values() if s.get("gpu")), None)) or "server"
    doc = {"pages_from": Path(a.pages).name, "prices_checked": "2026-12-23", "runs": res}
    (out / f"bench_{'FAKE' if a.fake else gpu}.json").write_text(json.dumps(doc, indent=1), encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()
