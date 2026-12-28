"""What public sources say about a mistake on the truck papers: an official circular and rulings of a High Court.

  python suite/rulings.py --fetch     downloads the rulings from their public addresses and compares them with the checksums in sources.json
  python suite/rulings.py --read      Patram reads every ruling (key as for track1/dispatch/run_cases.py); what it copies counts only if it is printed there
  python suite/rulings.py --count     holds the saved readings against expected.json, which was written before Patram read them; no key

The rulings come from the open archive of Indian High Court judgments (https://registry.opendata.aws/indian-high-court-judgments/, CC-BY-4.0, no account),
one from the site of LiveLaw. They explain what a mistake can lead to. They never change GO, HOLD or PERSON, and they are not legal advice.
Whether a truck, a GSTIN or an e-way bill really exists only the government sites can tell. They ask a person to sign in or to solve a
picture puzzle, so the program does not ask them: it gives the person the value and the address (official()).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
import urllib.request
from datetime import date, datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [p for p in (str(HERE.parent),) if p not in sys.path]
FOLDER = HERE / "rulings"
KINDS = {"VEHICLE": "a wrong vehicle number", "INVOICE NUMBER": "a wrong invoice or document number", "PART B EMPTY": "Part B of the e-way bill was not filled in", "OTHER": "something else"}
RESULTS = {"CANCELLED": "the order was cancelled", "DECIDE AGAIN": "the order was cancelled and the office must decide again", "KEPT": "the order was kept"}
PROMPT = """

The text above is a ruling of an Indian court about goods that were stopped on the road. Answer with JSON only:
{"kind": one of "VEHICLE" (a wrong vehicle number in the e-way bill), "INVOICE NUMBER" (a wrong invoice or document number in the e-way bill), "PART B EMPTY" (Part B of the e-way bill was not filled in), "OTHER",
 "written": the wrong number that stood in the e-way bill, copied exactly, or null,
 "right": the right number, copied exactly, or null,
 "result": one of "CANCELLED" (the court cancels the order and the matter ends), "DECIDE AGAIN" (the court cancels the order, but the office must decide or act again), "KEPT" (the court keeps the order),
 "amount": the amount of money demanded in this case, copied exactly, or null,
 "decided": the date of this ruling as YYYY-MM-DD,
 "reason": one sentence of the court itself that gives its reason, copied word for word}"""
END = """

The text above is the end of a court ruling. What does the court do with the order that was challenged? Answer with one of these only:
CANCELLED (the order is quashed or set aside and the matter ends)
DECIDE AGAIN (the order is quashed or set aside, but the office must decide or act again)
KEPT (the petition is dismissed or fails, so the order stays)"""
SAME_KIND = {"Same vehicle on e-way bill and lorry receipt": ("VEHICLE", "vehicle_number", "e2", "e3"),
             "Same invoice number on invoice and e-way bill": ("INVOICE NUMBER", "invoice_number", "e2", "e1")}
CIRCULAR = {"title": "Circular 64/38/2018-GST, Central Board of Indirect Taxes and Customs, 14 September 2018, paragraphs 5 and 6", "url": "https://gstcouncil.gov.in/sites/default/files/2024-06/circular_no.64.pdf"}
REPORTED = {"VEHICLE": {"text": "It does not always end well: the GST Appellate Tribunal in Lucknow kept a penalty of ₹5,01,322 for a wrong vehicle number that nobody could explain (Umedica Laboratories; a report, we have not read the order itself).",
                        "url": "https://taxguru.in/goods-and-service-tax/incorrect-vehicle-number-bill-without-satisfactory-explanation-attracts-gst-penalty-gstat-lucknow.html"}}
SITES = {"seller_gstin": ("Seller GSTIN", "https://services.gst.gov.in/services/searchtp"), "buyer_gstin": ("Buyer GSTIN", "https://services.gst.gov.in/services/searchtp"),
         "bill_number": ("E-way bill", "https://ewaybillgst.gov.in"), "vehicle_number": ("Vehicle", "https://vahan.parivahan.gov.in/nrservices/")}


# ---------------------------------------------------------------- reading
def pages(path: Path) -> list[str]:
    import pypdfium2

    from suite.common import PDF
    with PDF, pypdfium2.PdfDocument(str(path)) as pdf:
        return [pdf[i].get_textpage().get_text_range() for i in range(len(pdf))]


def flat(text) -> str:
    return re.sub(r"[^a-z0-9]+", " ", str(text).lower()).strip()


def dates(text: str) -> set[str]:
    out = set()
    for d, m, y in re.findall(r"\b(\d{1,2})[./-](\d{1,2})[./-](\d{4})\b", text):
        try:
            out.add(date(int(y), int(m), int(d)).isoformat())
        except ValueError:
            pass
    return out


def ending(text: str) -> str:
    """The last words of the court, without signatures."""
    return re.split(r"Order Date|Digitally signed", re.sub(r"\s+", " ", text))[0][-1500:]


def by_words(end: str) -> str | None:
    """The result from the usual words of a court alone."""
    end = end[-900:].lower()
    if re.search(r"petition (fails|is (hereby )?dismissed)|hereby dismissed|no case for interference", end):
        return "KEPT"
    if re.search(r"quashed|set[- ]aside", end):
        return "DECIDE AGAIN" if re.search(r"remand|fresh order|decide .{0,30}afresh|directed to carry out", end) else "CANCELLED"
    return None


def proved(got: dict, text: list[str], again: str = "") -> dict:
    """Only what is printed in the ruling. -> the values, the page of the reason, and what was refused
    again: a second look at the end of the ruling. The result counts if two of three agree: both looks and the usual words of a court."""
    whole, out, refused = flat(" ".join(text)), {}, []
    for k in ("written", "right", "amount", "reason"):
        v = got.get(k) or None
        if v is not None and (not flat(v) or f" {flat(v)} " not in f" {whole} "):
            refused.append(k)
            v = None
        out[k] = v
    if out["right"] and flat(out["right"]) == flat(out["written"] or ""):  # the wrong number cannot be the right one too
        refused.append("right")
        out["right"] = None
    out["kind"] = got.get("kind") if got.get("kind") in KINDS else "OTHER"
    if out["kind"] == "PART B EMPTY" and out["written"]:  # nothing was written there, so nothing wrong was written
        refused.append("written")
        out["written"] = None
    votes = [got.get("result"), next((k for k in RESULTS if again.strip().upper().startswith(k)), None), by_words(ending(" ".join(text)))]
    out["result"] = next((v for v in votes if v in RESULTS and votes.count(v) > 1), None)
    out["votes"] = votes
    out["decided"] = got.get("decided") if got.get("decided") in dates(" ".join(text)) else None
    refused += [k for k in ("result", "decided") if not out[k]]
    why = flat(out["reason"] or "")
    out["page"] = next((i for n in (len(why), 120, 80, 50) for i, t in enumerate(text, 1) if why and why[:n] in flat(t)), None)  # a sentence may run on to the next page
    return {**out, "refused": refused}


def sources() -> list[dict]:
    return json.loads((FOLDER / "sources.json").read_text(encoding="utf-8"))


def fetch() -> None:
    (FOLDER / "pdf").mkdir(parents=True, exist_ok=True)
    for s in sources():
        with urllib.request.urlopen(urllib.request.Request(s["url"], headers={"User-Agent": "Mozilla/5.0"}), timeout=60) as r:
            data = r.read()
        same = hashlib.sha256(data).hexdigest() == s["sha256"]
        if same:
            (FOLDER / "pdf" / f"{s['id']}.pdf").write_bytes(data)
        print("the same as ours " if same else "NOT the same, not kept ", s["id"], s["url"])


def read(ask) -> None:
    out = []
    for s in sources():
        text = pages(FOLDER / "pdf" / f"{s['id']}.pdf")
        raw = ask("\n".join(text)[:16000] + PROMPT, 700)
        m = re.search(r"\{.*\}", raw, re.S)
        try:
            got = json.loads(m[0]) if m else {}
        except ValueError:
            got = {}
        out.append({"id": s["id"], "said": raw, **proved(got, text, ask(ending(" ".join(text)) + END, 10))})
        print(s["id"], {k: v for k, v in out[-1].items() if k not in ("id", "said")})
    (FOLDER / "read.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8", newline="\n")


def count() -> tuple[int, int]:
    truth, right, all_ = {x["id"]: x for x in json.loads((FOLDER / "expected.json").read_text(encoding="utf-8"))}, 0, 0
    for r in json.loads((FOLDER / "read.json").read_text(encoding="utf-8")):
        for k, v in truth[r["id"]].items():
            if k != "id":
                all_, ok = all_ + 1, flat(r.get(k) or "") == flat(v or "")
                right += ok
                if not ok:
                    print(f"{r['id']}: {k} should be {v}, Patram gave {r.get(k)}")
        if not r["reason"]:
            print(f"{r['id']}: no sentence of the court could be proved")
    print(f"{right} of {all_} values right")
    return right, all_


# ---------------------------------------------------------------- for one truck
def differ(a: str, b: str) -> int:
    """In how many characters two numbers differ; spaces and dashes do not count."""
    a, b = (re.sub(r"[^A-Z0-9]", "", str(x).upper()) for x in (a, b))
    if len(a) == len(b):  # as the court counted: 3552 and 5332 differ in three
        return sum(x != y for x, y in zip(a, b))
    row = list(range(len(b) + 1))
    for i, x in enumerate(a, 1):
        row, old = [i], row
        for j, y in enumerate(b, 1):
            row.append(min(old[j] + 1, row[-1] + 1, old[j - 1] + (x != y)))
    return row[-1]


def known() -> list[dict]:
    """The rulings with what Patram read, if it could be proved."""
    f = FOLDER / "read.json"
    got = {r["id"]: r for r in json.loads(f.read_text(encoding="utf-8"))} if f.exists() else {}
    return [{**{k: s[k] for k in ("id", "case", "number", "court", "url")}, **{k: got[s["id"]][k] for k in ("kind", "written", "right", "result", "amount", "decided", "reason", "page")}}
            for s in sources() if s["id"] in got and got[s["id"]]["result"] and got[s["id"]]["kind"] != "OTHER"]


def official(values: dict) -> list[dict]:
    """Where a person can look a number up."""
    return [{"what": name, "value": str(v), "url": url} for k, (name, url) in SITES.items() if (v := values.get(f"{'e1' if k.endswith('gstin') else 'e2'}.{k}"))]


def for_truck(result: dict) -> dict:
    """result: a record of the module trucks. Only values that both looks read the same are compared."""
    fields = {f["key"]: f for f in result["fields"]}
    sure = {k: f["value"] for k, f in fields.items() if not f["doubt"] and f["value"] is not None}
    said, kinds = [], []
    for rule, (kind, key, wrong, other) in SAME_KIND.items():
        a, b = sure.get(f"{wrong}.{key}"), sure.get(f"{other}.{key}")
        if rule not in result["failed"] or not a or not b:
            continue
        n, name = differ(a, b), key.replace("_", " ")
        kinds.append((kind, n))
        said.append(f"The {name} on the e-way bill ({a}) differs from the other paper ({b}) in {n} character{'s' * (n != 1)}. " + (
            "The circular names one or two wrong characters as a small mistake: detention under section 129 may not be started for it, and the penalty is ₹500 under each act (₹1,000 under the IGST Act). "
            "This holds for a slip of the pen, not for another truck or another invoice." if n <= 2 else "That is more than the one or two characters that the circular names as a small mistake, so the goods can be detained."))
    look = result.get("read") or {}
    if "e2.vehicle_number" in look and look["e2.vehicle_number"] is None and look.get("e5.vehicle_number") is None:  # both looks found none
        kinds.append(("PART B EMPTY", 0))
        said.append("No vehicle number was found on the e-way bill. Look at the paper: if Part B is really empty, the bill is not valid for the road (paragraph 3 of the circular). The same court has decided such cases both ways.")
    rulings = [r for kind, _ in kinds for r in known() if r["kind"] == kind]
    for r in rulings:
        r["differ"] = differ(r["written"], r["right"]) if r["written"] and r["right"] and r["kind"] == "VEHICLE" else None
        r["said"] = RESULTS[r["result"]]
    return {"said": said, "circular": CIRCULAR if kinds else None, "rulings": rulings, "reported": [REPORTED[k] for k, _ in kinds if k in REPORTED], "official": official(sure),
            "limit": "The decision for this truck stays as it is. Rulings depend on their facts; this is no legal advice."}


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--fetch", action="store_true")
    p.add_argument("--read", action="store_true")
    p.add_argument("--count", action="store_true")
    a = p.parse_args()
    if a.fetch:
        fetch()
    if a.read:
        from patram_orch.reader import PatramOpenAI

        r = PatramOpenAI(base_url="https://api-fnvaqy8u.bharatgen.com/v1", model_id="auto")
        read(lambda prompt, n: r.client.chat.completions.create(model=r.model_id, temperature=0, max_tokens=n, messages=[{"role": "user", "content": prompt}]).choices[0].message.content or "")
    if a.count:
        count()


if __name__ == "__main__":
    print("started", datetime.now().isoformat(timespec="seconds"))
    main()
