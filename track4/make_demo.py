"""Build track4/demo: sample bills plus the answers Patram gave for them, so the app runs without a key or GPU.

Only development pages are used, never test pages. Needs track3/public_dev, track3/fresh and track4/answers.
"""
from __future__ import annotations

import json
import shutil

import collect
import engine as E
import readers

PUBLIC = ["syn_0_01782", "syn_0_01038", "syn_0_01468", "syn_0_00025", "syn_0_01849", "syn_0_00745", "syn_0_01970", "syn_0_00152"]
OURS = {"new_013": "wrong tax type", "new_018": "total does not add up", "new_028": "supplier GSTIN not valid", "new_036": "totals torn off",
        "new_026": "date in the future"}
TWICE = "syn_0_00025"  # the same picture added a second time


def main() -> None:
    out = E.HERE / "demo"
    shutil.rmtree(out / "bills", ignore_errors=True)
    (out / "bills").mkdir(parents=True, exist_ok=True)
    pages, rows = [], []
    for name, wanted in (("public_dev", PUBLIC), ("fresh", OURS)):
        by_id = {c["case_id"]: c for c in collect.load(name)}
        saved = readers.load_answers(E.HERE / "answers" / f"{name}.jsonl")
        for i in wanted:
            path = by_id[i]["path"]
            pages.append((i, path))
            img = readers.digest(path)
            rows += [r for k, r in saved.items() if k.startswith(img + ":")]
    pages.append((TWICE, dict(pages)[TWICE]))
    for n, (i, path) in enumerate(pages, 1):
        shutil.copyfile(path, out / "bills" / f"bill_{n:02d}{path.suffix}")
    with open(out / "answers.jsonl", "w", encoding="utf-8", newline="\n") as fh:
        fh.writelines(json.dumps(r, ensure_ascii=False) + "\n" for r in rows)
    k = len(PUBLIC)
    (out / "SOURCE.txt").write_text(
        f"bill_01 to bill_{k:02d} and the last picture: Divya52/indian-gst-invoices (Hugging Face), train split, CC BY 4.0, unchanged. Synthetic.\n"
        f"bill_{k + 1:02d} to bill_{k + len(OURS):02d}: our own synthetic bills (track3/fresh): " + ", ".join(OURS.values()) + ".\n"
        "answers.jsonl: answers of the hosted Patram 1.5 for these pictures, 23 to 26 Dec 2026.\n", encoding="utf-8", newline="\n")
    print(len(pages), "bills,", len(rows), "answers")


if __name__ == "__main__":
    main()
