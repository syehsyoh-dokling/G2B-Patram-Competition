"""The gate to Patram: the only process that holds the key. It speaks the OpenAI format, like a vLLM server.

It is not a business module, only the shared way to the model: one limit of calls per minute for all modules
together, and saved answers, so the same page and question never cost a second call.
SUITE_MODE  demo = saved answers only; hosted = the BharatGen API; own = your own server (PATRAM_UPSTREAM)
"""
from __future__ import annotations

import base64
import hashlib
import io
import json
import os
import threading
import time
from collections import Counter
from pathlib import Path

import httpx
from fastapi import FastAPI, HTTPException, Request
from starlette.concurrency import run_in_threadpool

from suite import placement
from suite.common import ROOT, data_folder, guard

MODE = os.environ.get("SUITE_MODE", "demo")
UPSTREAM = placement.HOSTED if MODE == "hosted" else os.environ.get("PATRAM_UPSTREAM", "http://localhost:8000/v1").rstrip("/")
GAP = 60 / float(os.environ.get("PATRAM_PER_MINUTE", "60")) if MODE == "hosted" else 0.0
DEMO, SCENARIOS, COMPANY = ROOT / "suite" / "demo_answers.jsonl", ROOT / "suite" / "scenarios" / "answers.jsonl", ROOT / "suite" / "company" / "answers.jsonl"

lock, count = threading.Lock(), Counter()
_next, _name, _headers = 0.0, None, None
http = httpx.Client(timeout=180)
app = guard(FastAPI(title="Gate to Patram 1.5", docs_url=None, redoc_url=None))


def load(path: Path) -> dict:
    return {r["key"]: r["text"] for r in map(json.loads, path.read_text(encoding="utf-8").splitlines())} if path.exists() else {}


OWN = data_folder("patram") / "answers.jsonl"
saved = {**load(DEMO), **load(SCENARIOS), **load(COMPANY), **load(OWN)}


def key_of(body: dict) -> str:
    """The same picture (by its pixels), text and answer length = the same question."""
    from PIL import Image

    h = hashlib.sha256(str(body.get("max_tokens")).encode())
    for m in body["messages"]:
        for c in m["content"] if isinstance(m["content"], list) else [{"type": "text", "text": m["content"]}]:
            if c["type"] == "text":
                h.update(b"T" + c["text"].encode())
            else:
                url = c["image_url"]["url"]
                if not url.startswith("data:image/"):
                    raise ValueError("pictures must be sent as data")  # never fetch an address for a caller
                img = Image.open(io.BytesIO(base64.b64decode(url.split(",", 1)[1]))).convert("RGB")
                h.update(b"I" + str(img.size).encode() + img.tobytes())
    return h.hexdigest()[:32]


def headers() -> dict:
    global _headers
    if _headers is None:
        k = placement.key(UPSTREAM) if placement.may_carry_key(UPSTREAM) else ""
        _headers = {"Authorization": f"Bearer {k}"} if k else {}
    return _headers


def model_name() -> str:
    """The hosted server renamed its model once, so its own list is asked."""
    global _name
    if _name is None:
        r = http.get(f"{UPSTREAM}/models", headers=headers())
        r.raise_for_status()
        _name = r.json()["data"][0]["id"]
    return _name


def ask(body: dict) -> str:
    global _next
    for turn in range(6):
        with lock:
            at = max(time.time(), _next)
            _next = at + GAP
        time.sleep(max(0.0, at - time.time()))
        try:
            r = http.post(f"{UPSTREAM}/chat/completions", headers=headers(), json={"messages": body["messages"], "max_tokens": body.get("max_tokens", 1024),
                                                                                  "temperature": 0, "model": model_name()})
            if r.status_code == 200:
                count["asked"] += 1
                return r.json()["choices"][0]["message"]["content"] or ""
            if r.status_code not in (408, 429) and r.status_code < 500:
                break
        except httpx.HTTPStatusError as exc:  # the list of models was refused: asking again does not help
            if exc.response.status_code not in (408, 429) and exc.response.status_code < 500:
                raise HTTPException(403, "Patram refused the key, or there is none") from exc
        except httpx.HTTPError:
            pass
        count["waited"] += 1
        time.sleep(min(30, 2 ** turn))
    raise HTTPException(502, "Patram did not answer")


@app.get("/health")
def health():
    return {"module": "patram", "ok": True, "mode": MODE, "saved_answers": len(saved), **count}


@app.get("/v1/models")
def models():
    return {"object": "list", "data": [{"id": "patram", "object": "model"}]}


@app.post("/v1/chat/completions")
async def chat(request: Request):
    body = await request.json()

    def run() -> str:
        try:
            k = key_of(body)
        except (KeyError, TypeError, ValueError, OSError) as exc:
            raise HTTPException(400, "not a valid question") from exc
        if k in saved:
            count["from_saved"] += 1
            return saved[k]
        if MODE == "demo":
            raise HTTPException(404, "not in the demo")
        text = ask(body)
        with lock:
            saved[k] = text
            with open(OWN, "a", encoding="utf-8", newline="\n") as fh:
                fh.write(json.dumps({"key": k, "text": text}, ensure_ascii=False) + "\n")
        return text

    text = await run_in_threadpool(run)
    return {"id": "gate", "object": "chat.completion", "created": int(time.time()), "model": "patram",
            "choices": [{"index": 0, "finish_reason": "stop", "message": {"role": "assistant", "content": text}}]}
