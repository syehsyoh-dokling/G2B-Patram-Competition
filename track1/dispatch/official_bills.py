"""The three printed e-way bills in the official user manual of the e-way bill system (NIC), read by Patram.

The papers of the other sets are drawn by us. These are not: they show the real form, printed by the real system, with the test entries of NIC.
A bill alone has no invoice and no lorry receipt, so there is no GO or HOLD here. The question is only: which values may be trusted?

  python track1/dispatch/official_bills.py                 score the saved answers, no key
  python track1/dispatch/official_bills.py --read FOLDER   read p32.png, p46.png and p80.png again (key needed)

The pictures are cut out of pages 32, 46 and 80 of the manual, version 1.6 of 1 January 2023, and enlarged two times. They are not in the repository:
https://epch.in/sites/default/files/policies/gst/usermanual_ewb.pdf (a copy of the manual, 9.9 MB)
TRUTH was typed from the pictures before the first look. On p32 four values are too blurred for us as well: they are not scored, and marked "?".
"""
import json
import re
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import realform  # noqa: E402
from run_cases import clean, gst, parse, prompt  # noqa: E402

SAVED = HERE / "results/reads_official.jsonl"
NAMES = ("bill_number", "generated_date", "valid_until", "distance_km", "invoice_number", "invoice_date", "seller_gstin", "buyer_gstin", "invoice_value", "vehicle_number")
TRUTH = {  # None: the bill does not print it. p80 has two vehicles; the newest stands first
    "p32": ("131564210258", "2022-12-03", "?", "?", "?", "2022-12-03", "29BTNPK6274K1ZK", "37BZNPM9430M1KL", "?", "KA12BA1234"),
    "p46": ("101564298383", "2022-12-03", "2022-12-21", 360, "doc/005/hj2", None, "29BTNPK6274K1ZK", "37BZNPM9430M1KL", 1, "KA12BE2345"),
    "p80": ("171566480033", "2022-12-08", "2022-12-26", 357, "hj73d", "2022-12-08", None, "37BZNPM9430M1KL", 1, "KA12BA1234")}
LOOKS = ("e2", "e5", "e8", "e11")


def read(folder: Path, blocks: dict):
    from patram_orch.reader import PatramOpenAI
    model = PatramOpenAI(base_url="https://api-fnvaqy8u.bharatgen.com/v1", model_id="auto")

    def one(job):
        t = time.time()
        raw = model._chat(folder / f"{job[0]}.png", prompt(blocks[job[1]]), False, max_tokens=500)
        return {"bill": job[0], "block": job[1], "raw": raw, "seconds": round(time.time() - t, 2)}

    with ThreadPoolExecutor(4) as pool:
        rows = list(pool.map(one, [(b, x) for b in TRUTH for x in LOOKS]))
    SAVED.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8", newline="\n")


def same(v, kind):
    v = clean(v, kind)
    return re.sub(r"[\W_]", "", str(v)).upper() if v is not None and kind not in ("num", "money", "date") else v


def score(form: bool, talk: bool) -> dict:
    """form: with realform.py, as in the application. It was made after seeing these three bills, so that line is no test result."""
    blocks = {b["id"]: b for b in json.loads((HERE / "workflow4.json").read_text(encoding="utf-8"))["blocks"]}
    kind = {f["key"]: f["kind"] for f in blocks["e2"]["fields"]}
    got = {}
    for line in SAVED.read_text(encoding="utf-8").splitlines():
        r = json.loads(line)
        v = parse(r["raw"])
        if form:
            v = {k.split(".")[1]: x for k, x in realform.tidy({f"{r['block']}.{k}": clean(x, kind[k]) for k, x in v.items() if k in kind}).items()}
        got[r["bill"], r["block"]] = v
    total = {"alone right": 0, "alone wrong": 0, "accepted right": 0, "accepted wrong": 0, "to a person": 0}
    for bill, truth in TRUTH.items():
        for name, true in zip(NAMES, truth):
            k = kind[name]
            looks = [same(got[bill, b].get(name), k) for b in LOOKS if b != "e11" or name in got[bill, "e11"]]
            best = max(looks, key=looks.count)
            sure = looks.count(best) >= 2 and best is not None
            if "gstin" in name:
                sure = sure and gst.gstin_ok(best)
            if name == "bill_number":
                sure = sure and len(best) == 12
            if true == "?":
                if talk:
                    print(f"{bill} {name:15} not scored   looks {[str(x) for x in looks]}  {'accepted' if sure else 'to a person'}")
                continue
            want = same(true, k)
            total["alone right" if looks[0] == want else "alone wrong"] += 1
            result = "to a person" if not sure and not (best is None and want is None and looks.count(None) == len(looks)) else "accepted right" if best == want else "accepted wrong"
            total[result] += 1
            if talk and (looks[0] != want or result != "accepted right"):
                print(f"{bill} {name:15} printed {want}   looks {[str(x) for x in looks]}  {result}")
    return total


if __name__ == "__main__":
    if "--read" in sys.argv:
        read(Path(sys.argv[sys.argv.index("--read") + 1]), {b["id"]: b for b in json.loads((HERE / "workflow4.json").read_text(encoding="utf-8"))["blocks"]})
    print("first run, the rules of the workflow:", score(False, True))
    print("with realform.py, made afterwards:", score(True, True))
