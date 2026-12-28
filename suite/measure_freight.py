"""What is due for the transport, and may it be paid? 60 drawn lorry receipts and 12 drawn price papers that were not used to build the module.

  python suite/measure_freight.py --make            draw the cases once, with what must come out (suite/freight_cases/cases.json); the pages are drawn again from the seed when needed
  python suite/measure_freight.py --ask <folder>    draw the pages into the folder and ask the hosted Patram (144 questions); can be stopped and started again
  python suite/measure_freight.py                   score the saved answers, no key

Of the 60 receipts 36 are in order; 8 say that the sender paid the transport, 8 are torn above the weight, and 8 are another paper (a weighbridge slip).
"""
from __future__ import annotations

import json
import random
import sys
import time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path
from threading import Lock

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "track1" / "dispatch"), str(ROOT / "suite"), str(ROOT)]
from suite import haulage as H  # noqa: E402

HOME, SEED, PER_MINUTE = ROOT / "suite" / "freight_cases", 552611, 85
CASES, READS = HOME / "cases.json", HOME / "answers.jsonl"
KINDS = ["fine"] * 36 + ["paid"] * 8 + ["torn"] * 8 + ["other"] * 8
SCANS = ("clean", "blur", "skew", "photocopy")
PAID = ("Paid", "PAID", "Prepaid by consignor", "Freight paid")
FIRMS = ("Godavari Freight Lines", "Aravalli Logistics", "Betwa Transport Service", "Kaveri Cargo Movers")
TOWNS = ("Pune", "Nashik", "Indore", "Jaipur", "Kota", "Nagpur", "Vapi", "Hubballi", "Salem", "Rajkot")


def draw(folder: Path | None) -> dict:
    """The same pages every time. Without a folder only the answers that must come out are worked out."""
    import make_archive as A
    import make_cases as M
    import numpy as np

    rng, nprng, out = random.Random(SEED), np.random.default_rng(SEED), {"receipts": [], "papers": []}
    order = KINDS[:]
    rng.shuffle(order)
    for n, kind in enumerate(order):
        c = M.build(M.TEST[0], rng)  # papers in order
        i = c["info"]
        hand, cond, per = rng.random() < 0.4, SCANS[n % 4], "tonne" if kind == "torn" else rng.choice(("tonne", "tonne", "trip"))
        page = M.draw_receipt(c, rng, hand)
        freight = "To be billed"
        if kind == "paid":
            freight = rng.choice(PAID)
            page.dr.rectangle((552, 1072, 1150, 1132), fill="white")
            page.text((560, 1078), freight, 32 if hand else 26, kind="hand" if hand else page.kind, fill=(25, 35, 120) if hand else "black")
        elif kind == "torn":
            M.damage({"lorry_receipt": page}, c, "torn_receipt", rng)
        elif kind == "other":
            page = M.draw_weighbridge(c, rng)
        price = Decimal(rng.randrange(90000, 420000, 5) if per == "tonne" else rng.randrange(900000, 4200000, 500)) / 100
        due = (price * i["weight"] / 1000 if per == "tonne" else price).quantize(Decimal("0.01"), ROUND_HALF_UP)
        name = f"receipt_{n:02d}"
        img = M.scan(page.img, cond, rng, nprng)
        if folder:
            img.convert("RGB").save(folder / f"{name}.jpg", quality=88 if cond == "clean" else 62)
        out["receipts"].append({"id": name, "kind": kind, "scan": cond, "handwritten": hand, "gold": {"transporter": i["carrier"], "receipt_number": c["lorry_receipt"]["receipt_number"], "from_place": M.STATES[i["s"]], "to_place": M.STATES[i["b"]], "weight_kg": str(i["weight"]), "freight": freight},
                                "rate": {"id": 1, "transporter": i["carrier"], "from_place": M.STATES[i["s"]], "to_place": M.STATES[i["b"]], "per": per, "price": f"{price:.2f}", "valid_from": "2026-04-01", "valid_until": None},
                                "expected": {"fine": "READY", "paid": "HOLD", "torn": "PERSON", "other": "PERSON"}[kind], "amount": str(due) if kind == "fine" else None})
    for n in range(12):
        firm, rows, places = rng.choice(FIRMS), [], rng.sample(TOWNS, 4)
        for town in places[:3]:
            per = rng.choice(("tonne", "trip"))
            rows.append({"from_place": town, "to_place": places[3], "per": per, "price": f"{Decimal(rng.randrange(90000, 420000, 5) if per == 'tonne' else rng.randrange(900000, 4200000, 500)) / 100:.2f}"})
        wait, words = A.money(rng.randrange(200, 900)), {"tonne": rng.choice(("per tonne", "per MT", "for 1,000 kg")), "trip": rng.choice(("per trip", "full truck", "per vehicle"))}
        head = [("h", firm), ("p", f"Rate agreement {rng.randrange(100, 999)}/2026 with Tapti Wholesale"), ("p", rng.choice(("Valid from 1 April 2026 to 31 March 2027.", "In force: 01/04/2026 - 31/03/2027")))]
        body = [("t", [["From", "To", "Basis", "Rate (Rs)"], *[[r["from_place"], r["to_place"], words[r["per"]], A.money(float(r["price"]))] for r in rows]])] if n % 2 else [("p", f"{k}. {r['from_place']} to {r['to_place']}: Rs {A.money(float(r['price']))} {words[r['per']]}.") for k, r in enumerate(rows, 1)]
        img, cond = A.page([*head, *body, ("p", f"Waiting after six hours: Rs {wait} per hour. Night unloading: Rs 750.00."), ("p", "Signed (synthetic)")]), SCANS[n % 4]
        img = M.scan(img, cond, rng, nprng)
        if folder:
            img.convert("RGB").save(folder / f"paper_{n:02d}.jpg", quality=88 if cond == "clean" else 62)
        out["papers"].append({"id": f"paper_{n:02d}", "scan": cond, "gold": {"transporter": firm, "valid_from": "2026-04-01", "valid_until": "2027-03-31", "rows": rows}})
    return out


def saved() -> dict:
    return {(r["id"], r["look"]): r["raw"] for r in map(json.loads, READS.read_text(encoding="utf-8").splitlines())} if READS.exists() else {}


def ask(folder: Path) -> None:
    from patram_orch.reader import PatramOpenAI

    folder.mkdir(parents=True, exist_ok=True)
    cases, have, lock, turn = draw(folder), saved(), Lock(), [0.0]
    if cases != json.loads(CASES.read_text(encoding="utf-8")):
        raise SystemExit("the drawn pages are not the ones of cases.json")
    model = PatramOpenAI(base_url="https://api-fnvaqy8u.bharatgen.com/v1", model_id="auto")

    def look(job: tuple) -> None:
        name, k, prompt, size = job
        with lock:
            at = max(time.time(), turn[0])
            turn[0] = at + 60 / PER_MINUTE
        time.sleep(max(0.0, at - time.time()))
        raw = model._chat(str(folder / f"{name}.jpg"), prompt, False, max_tokens=size)
        with lock:
            fh.write(json.dumps({"id": name, "look": k, "raw": raw}, ensure_ascii=False) + "\n")
            fh.flush()

    jobs = [(c["id"], k, p, size) for kind, prompts, size in (("receipts", H.RECEIPT, 300), ("papers", H.PRICES, 900)) for c in cases[kind] for k, p in enumerate(prompts) if (c["id"], k) not in have]
    with open(READS, "a", encoding="utf-8", newline="\n") as fh, ThreadPoolExecutor(8) as ex:
        list(ex.map(look, jobs))
    print(len(jobs), "questions asked")


def score() -> None:
    cases, have = json.loads(CASES.read_text(encoding="utf-8")), saved()
    say = lambda v: json.dumps(v, ensure_ascii=False)  # noqa: E731
    got, alone, wrong_first, wrong_both, values, doubt = Counter(), Counter(), 0, 0, 0, 0
    bad = []
    for c in cases["receipts"]:
        two = [have[(c["id"], k)] for k in (0, 1)]
        for name, texts, count in (("both", two, got), ("first", [two[0]] * 2, alone)):  # alone: the first look is believed
            v = H.receipt(texts)
            d = H.decide({"truck": "GO", "arrived": "2026-12-11", "read": v, "billed": None, "chosen": None}, [c["rate"]], [])
            ok = d["outcome"] == c["expected"] and (c["expected"] != "READY" or d["amount"] == c["amount"])
            count["right"] += ok
            count["paid wrong"] += d["outcome"] == "READY" and not ok
            count["fine, left to a person"] += c["kind"] == "fine" and d["outcome"] != "READY"
            if name == "both" and not ok:
                bad.append((c["id"], c["kind"], c["scan"], c["expected"], d["outcome"], d["why"], v["doubt"]))
            if c["kind"] == "fine":
                same = lambda k: H.plain(v[k]) == H.plain(c["gold"][k]) if k in ("transporter", "from_place", "to_place") else str(v[k] or "").upper() == c["gold"][k].upper()  # noqa: E731, B023
                miss = [k for k in c["gold"] if v[k] is not None and not same(k)]
                if name == "both":
                    values, wrong_both, doubt = values + len(c["gold"]), wrong_both + len(miss), doubt + sum(v[k] is None for k in c["gold"])
                else:
                    wrong_first += len(miss)
    n = len(cases["receipts"])
    problems = sum(c["kind"] != "fine" for c in cases["receipts"])
    print(f"{n} lorry receipts, {problems} of them must not be paid as they are\n\n| | rules + two looks | first look alone |\n|---|---|---|")
    for k in ("right", "paid wrong", "fine, left to a person"):
        print(f"| {k} | {got[k]} | {alone[k]} |")
    print(f"| wrong values accepted, of {values} | {wrong_both} | {wrong_first} |\n\nvalues left to a person: {doubt}")
    for b in bad:
        print("  ", *b)
    rows = right = sure_wrong = missed = extra = heads = 0
    for c in cases["papers"]:
        x, g = H.prices([[have[(c["id"], k)] for k in (0, 1)]]), c["gold"]
        key = lambda r: (H.plain(r["from_place"]), H.plain(r["to_place"]), r["per"], r["price"])  # noqa: E731
        want, sure = {key(r) for r in g["rows"]}, {key(r) for r in x["rows"] if r["sure"]}
        rows, right, sure_wrong = rows + len(want), right + len(want & sure), sure_wrong + len(sure - want)
        missed, extra = missed + len(want - {key(r) for r in x["rows"]}), extra + sum(not r["sure"] for r in x["rows"])
        heads += all((H.plain(x[k]) == H.plain(g[k])) for k in ("transporter", "valid_from", "valid_until"))
        if want != sure:
            print("  ", c["id"], c["scan"], "wanted", say(sorted(want)), "got", say(sorted(sure)))
    print(f"\n{len(cases['papers'])} price papers with {rows} prices: {right} read twice the same and right, {sure_wrong} read twice the same and wrong, {missed} missing, {extra} marked as doubtful; company and days right on {heads}")


if __name__ == "__main__":
    if "--make" in sys.argv:
        HOME.mkdir(exist_ok=True)
        CASES.write_text(json.dumps(draw(None), ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
        print("cases drawn")
    elif "--ask" in sys.argv:
        ask(Path(sys.argv[sys.argv.index("--ask") + 1]))
    else:
        score()
