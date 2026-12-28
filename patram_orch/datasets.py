"""Dataset loaders. Each item: id, image (absolute path), question, gold answer, how to compare.

- synthetic_beams: made by data/make_synthetic_beams.py (has gold reads, so the mock reader works).
- tatdqa: TAT-DQA (CC BY 4.0), downloaded by you from the official Google Drive link in
  github.com/NExTplusplus/TAT-DQA. Use the dev split for evaluation; never train on test.
  The field names below follow the TAT-QA family. Check them against the real file on the first
  run: the loader stops with the keys it found if they differ.
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Optional


@dataclass
class Item:
    id: str
    image: str
    question: str
    answer: Any                      # float, or list[str] for span answers
    unit: Optional[str] = None       # answer unit for engineering items
    scale: str = "none"              # TAT-DQA scale
    rel_tol: float = 1e-3
    gold_read: Optional[dict] = None
    meta: dict = field(default_factory=dict)


def load_synthetic_beams(data_dir: str) -> list[Item]:
    root = Path(data_dir)
    items = []
    for line in open(root / "items.jsonl", encoding="utf-8"):
        r = json.loads(line)
        items.append(Item(id=r["id"], image=str(root / r["image"]), question=r["question"],
                          answer=r["answer"], unit=r["unit"], rel_tol=5e-3, gold_read=r["gold_read"]))
    return items


def _render_pdf_page(pdf: Path, page_no: int, out_png: Path, dpi: int = 150) -> None:
    import pypdfium2 as pdfium  # Apache-2.0 / BSD-3

    doc = pdfium.PdfDocument(str(pdf))
    doc[page_no - 1].render(scale=dpi / 72).to_pil().save(out_png)


def load_tatdqa(data_dir: str, split: str = "dev") -> list[Item]:
    root = Path(data_dir)
    candidates = sorted(root.glob(f"*{split}*.json"))
    if not candidates:
        raise FileNotFoundError(f"no *{split}*.json in {root}")
    data = json.load(open(candidates[0], encoding="utf-8"))
    cache = root / "_pages"
    cache.mkdir(exist_ok=True)
    items = []
    for entry in data:
        if "doc" not in entry or "questions" not in entry:
            raise KeyError(f"unexpected TAT-DQA layout, keys found: {sorted(entry)}")
        doc = entry["doc"]
        uid, page = doc["uid"], int(doc.get("page", 1))
        png = cache / f"{uid}_p{page}.png"
        if not png.exists():
            pdf = next(root.rglob(f"{uid}.pdf"), None)
            if pdf is None:
                continue
            _render_pdf_page(pdf, page, png)
        for qd in entry["questions"]:
            missing = {"uid", "question", "answer", "scale"} - set(qd)
            if missing:
                raise KeyError(f"question missing {missing}; keys found: {sorted(qd)}")
            items.append(Item(id=qd["uid"], image=str(png), question=qd["question"], answer=qd["answer"],
                              scale=(qd.get("scale") or "none").lower(),
                              meta={"answer_type": qd.get("answer_type"), "derivation": qd.get("derivation")}))
    return items


LOADERS = {"synthetic_beams": load_synthetic_beams, "tatdqa": load_tatdqa}
