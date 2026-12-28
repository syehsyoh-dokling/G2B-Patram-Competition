"""Readers: the only place the model is called.

- PatramHF: Patram 1.5 through Transformers (default on Kaggle 2xT4, FP16, device_map="auto").
- PatramOpenAI: Patram served by vLLM; JSON schema enforced by vLLM structured outputs.
- MockReader: replays gold reads with controlled misreads, to test the orchestrator without a GPU.
  Its numbers say nothing about Patram.

Every reader returns a ReadOut or raises ReadError. It never returns an answer
to a computed question except in `answer_direct`, which exists only for the
baseline ("Patram alone").
"""
from __future__ import annotations

import base64
import io
import json
import os
import random
import re
from pathlib import Path
from urllib.parse import urlparse

from pydantic import ValidationError

from .contract import ReadOut

MODEL_ID = "bharatgenai/Patram1.5-7B"


class ReadError(RuntimeError):
    pass


_GUIDE = """You read one document page image and fill a JSON object. Do NOT solve or compute anything:
only copy what is printed, and describe what must be computed.

Rules:
- task: "beam" for a beam/structural problem, "table_aggregate" for a question answered by one
  operation over one table column, "formula" when the answer is arithmetic over values on the page,
  "lookup" when the answer is printed on the page as is.
- Every number goes in a Quantity with value (as printed, without commas), unit (as printed) and
  evidence (the exact text you read it from). If a value is unreadable, set value to null.
- formula: expression uses ONLY quantity names, + - * / ** and parentheses.
- table_aggregate: copy the table rows exactly as text, then set aggregate.op, aggregate.column and
  aggregate.rows (row labels, in the order the question uses them).
- beam: support, length, E, I and every load with its magnitude and, for point loads, its distance
  from the LEFT end. A cantilever is fixed at the left end.
- scale: "thousand", "million", "billion" or "percent" if the page says values are in that scale.
- confident: false if anything needed is unclear, missing or contradictory; give abstain_reason.
Return only the JSON object."""

_VARIANT_HINT = {
    "A": "",
    "B": "\nRead the page twice: first list every number with its unit, then fill the JSON from that list.",
    "C": "\nBe strict: if any digit or unit is uncertain, set confident to false.",
}


def build_prompt(question: str, variant: str) -> str:
    schema = json.dumps(ReadOut.model_json_schema())
    return f"{_GUIDE}{_VARIANT_HINT.get(variant, '')}\n\nQuestion: {question}\n\nJSON schema:\n{schema}"


def parse_readout(text: str) -> ReadOut:
    m = re.search(r"\{.*\}", text, re.S)
    if not m:
        raise ReadError("model did not return JSON")
    try:
        return ReadOut.model_validate(json.loads(m.group(0)))
    except (json.JSONDecodeError, ValidationError) as exc:
        raise ReadError(f"JSON does not fit the contract: {str(exc)[:300]}") from exc


def _image_data_url(path: str | Path) -> str:
    data = Path(path).read_bytes()
    mime = "image/png" if str(path).lower().endswith(".png") else "image/jpeg"
    return f"data:{mime};base64,{base64.b64encode(data).decode()}"


REVISION = "02bef1fe7f87ee19288aacca852a7314567e3d96"  # version of 26 Nov 2026
STOP_TOKENS = ("<|im_end|>", "<|endoftext|>")  # end of a turn in the chat template, end of text


class PatramHF:
    """Transformers backend. On 2xT4: FP16 (T4 has no BF16) split over both GPUs."""

    name = "patram-hf"

    def __init__(self, model_id: str = MODEL_ID, dtype: str = "float16", max_new_tokens: int = 1536):
        import torch
        from transformers import AutoModelForImageTextToText, AutoProcessor

        self.torch = torch
        self.processor = AutoProcessor.from_pretrained(model_id, revision=REVISION, trust_remote_code=True)
        self.model = AutoModelForImageTextToText.from_pretrained(
            model_id, revision=REVISION, trust_remote_code=True, torch_dtype=getattr(torch, dtype), device_map="auto"
        )
        self.model.eval()
        self.max_new_tokens = max_new_tokens
        # Set the stop tokens here. transformers ignores a failed download of generation_config.json without a
        # word; in the run of 23 Dec 2026 Patram then never stopped and every answer ran to the token limit.
        tok = self.processor.tokenizer
        self.stop_ids = [tok.convert_tokens_to_ids(t) for t in STOP_TOKENS]
        if None in self.stop_ids or len(set(self.stop_ids)) < len(STOP_TOKENS):
            raise RuntimeError(f"stop tokens {STOP_TOKENS} not found in the tokenizer: {self.stop_ids}")

    def _generate(self, image_path: str, prompt: str, max_new_tokens: int | None = None) -> str:
        from PIL import Image

        img = Image.open(image_path).convert("RGB")
        messages = [{"role": "user", "content": [{"type": "image", "image": img}, {"type": "text", "text": prompt}]}]
        # NOTE: check this call against examples/hf_examples.py in the model repo on the first run.
        inputs = self.processor.apply_chat_template(
            messages, add_generation_prompt=True, tokenize=True, return_dict=True, return_tensors="pt"
        ).to(self.model.device)
        with self.torch.inference_mode():
            out = self.model.generate(**inputs, max_new_tokens=max_new_tokens or self.max_new_tokens, do_sample=False,
                                      eos_token_id=self.stop_ids)
        return self.processor.decode(out[0][inputs["input_ids"].shape[-1]:], skip_special_tokens=True)

    def extract(self, image_path: str, question: str, variant: str = "A") -> ReadOut:
        return parse_readout(self._generate(image_path, build_prompt(question, variant)))

    def answer_direct(self, image_path: str, question: str) -> str:
        return self._generate(image_path, f"{question}\nAnswer with the final value and its unit only.")

    def transcribe(self, image_path: str) -> str:
        return self._generate(image_path, "Transcribe this page to Markdown. Keep tables as Markdown tables.")


def api_key() -> str:
    """Key for a hosted server, see patram_orch/keys.py. Never printed or logged."""
    from patram_orch.keys import key

    return key("PATRAM_API_KEY")


class PatramOpenAI:
    """vLLM backend (`vllm serve bharatgenai/Patram1.5-7B --dtype half --tensor-parallel-size 2`)."""

    name = "patram-vllm"

    def __init__(self, base_url: str = "http://localhost:8000/v1", model_id: str = MODEL_ID):
        from openai import OpenAI

        # The key goes only to a server that was named on purpose, and never over plain http.
        local = urlparse(base_url).hostname in ("localhost", "127.0.0.1")
        if not local and not base_url.startswith("https://"):
            raise ValueError("a hosted server needs an https address")
        # Retries wait longer each time, which also handles the rate limit of a hosted server.
        self.client = OpenAI(base_url=base_url, api_key="EMPTY" if local else api_key() or "EMPTY",
                             max_retries=8, timeout=900 if local else 180)  # a local GPU can need minutes for a long page
        if model_id == "auto":
            # The hosted server renamed the model on 23 Dec 2026 ("patram" -> "patram1.5-7B"), so take the name it offers.
            names = [m.id for m in self.client.models.list().data]
            if len(names) != 1:
                raise ValueError(f"choose a model: {names}")
            model_id = names[0]
        self.model_id = model_id

    def _chat(self, image_path: str, prompt: str, schema: bool, max_tokens: int = 1536) -> str:
        kwargs = {}
        if schema:
            kwargs["response_format"] = {
                "type": "json_schema",
                "json_schema": {"name": "readout", "schema": ReadOut.model_json_schema()},
            }
        r = self.client.chat.completions.create(
            model=self.model_id,
            temperature=0,
            max_tokens=max_tokens,
            messages=[{"role": "user", "content": [
                {"type": "image_url", "image_url": {"url": _image_data_url(image_path)}},
                {"type": "text", "text": prompt},
            ]}],
            **kwargs,
        )
        return r.choices[0].message.content or ""

    def extract(self, image_path: str, question: str, variant: str = "A") -> ReadOut:
        return parse_readout(self._chat(image_path, build_prompt(question, variant), schema=True))

    def answer_direct(self, image_path: str, question: str) -> str:
        return self._chat(image_path, f"{question}\nAnswer with the final value and its unit only.", schema=False)

    def transcribe(self, image_path: str) -> str:
        return self._chat(image_path, "Transcribe this page to Markdown. Keep tables as Markdown tables.", schema=False)


class MockReader:
    """Replays the gold read of each item, with seeded misreads. For pipeline tests only."""

    name = "mock"

    def __init__(self, gold_by_image: dict[str, dict], p_misread: float = 0.15, p_unsure: float = 0.05, seed: int = 0):
        self.gold = gold_by_image
        self.p_misread, self.p_unsure, self.seed = p_misread, p_unsure, seed
        self.calls: dict[str, int] = {}

    def extract(self, image_path: str, question: str, variant: str = "A") -> ReadOut:
        key = f"{image_path}|{variant}"
        n = self.calls.get(key, 0)
        self.calls[key] = n + 1
        rng = random.Random(f"{self.seed}|{key}|{n}")
        data = json.loads(json.dumps(self.gold[str(image_path)]))
        if rng.random() < self.p_unsure:
            data["confident"] = False
            data["abstain_reason"] = "simulated: page unclear"
        if rng.random() < self.p_misread:
            _corrupt_one_number(data, rng)
        return ReadOut.model_validate(data)

    def answer_direct(self, image_path: str, question: str) -> str:
        raise NotImplementedError("the baseline needs the real model")

    def transcribe(self, image_path: str) -> str:
        raise NotImplementedError("transcription needs the real model")


def _corrupt_one_number(data: dict, rng: random.Random) -> None:
    """Simulate a typical misread: a dropped or extra digit (value x10 or /10)."""
    slots = []

    def walk(o):
        if isinstance(o, dict):
            if isinstance(o.get("value"), (int, float)) and "name" in o:
                slots.append(o)
            for v in o.values():
                walk(v)
        elif isinstance(o, list):
            for v in o:
                walk(v)

    walk(data)
    if slots:
        s = rng.choice(slots)
        s["value"] = s["value"] * rng.choice([10, 0.1])
