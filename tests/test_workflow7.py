"""workflow7.json: workflow6.json and one look at the pages behind the three papers. No network."""
import json
import sys
from pathlib import Path

import pytest

D = Path(__file__).resolve().parents[1] / "track1" / "dispatch"
sys.path.insert(0, str(D))
import build_workflow7 as seven  # noqa: E402
import playground as pg  # noqa: E402
import run_cases as rc  # noqa: E402

FLOW, OLD = (json.loads((D / f"workflow{n}.json").read_text(encoding="utf-8")) for n in (7, 6))
CASES = [json.loads(x) for x in (D / "layouts2" / "cases.jsonl").read_text(encoding="utf-8").splitlines()]
GOOD = next(c for c in CASES if c["expected"] == "GO")
OWN = GOOD["gold"]["invoice"]["invoice_number"]


def decide(case: dict, kind, title, number) -> dict:
    look = {"page_kind": kind, "document_title": title, "invoice_number": number}
    kinds = {f["key"]: f["kind"] for b in FLOW["blocks"] if b["id"] == "e13" for f in b["fields"]}
    return pg.run_checks(FLOW, rc.case_values(case, OLD, {}, True) | {f"e13.{k}": pg.value(v, kinds[k]) for k, v in look.items()})


def test_the_file_is_what_the_script_writes_and_the_twelve_looks_are_those_of_version_6():
    assert seven.workflow() == FLOW
    assert [b for b in FLOW["blocks"] if b["type"] == "extract"][:12] == [b for b in OLD["blocks"] if b["type"] == "extract"]
    assert next(b for b in FLOW["blocks"] if b["id"] == "c2")["rules"] == next(b for b in OLD["blocks"] if b["id"] == "c2")["rules"]


def test_a_pdf_with_three_pages_is_decided_as_before():
    """There is no page 4, so the Playground reads page 1 again: the truck's own invoice."""
    for c in CASES:
        own = c["gold"]["invoice"]["invoice_number"]
        assert decide(c, "INVOICE", "Tax Invoice", own) == pg.run_checks(OLD, rc.case_values(c, OLD, {}, True)), c["case_id"]


@pytest.mark.parametrize("kind, title, number, outcome", [
    ("INVOICE", "TAX INVOICE", "SYN/2627/9999", "PERSON"), ("INVOICE", "TAX INVOICE", None, "PERSON"), ("INVOICE", None, "SYN/2627/9999", "PERSON"),
    ("EWAY", "e-Way Bill", None, "PERSON"), ("LORRY", "Lorry Receipt", OWN, "PERSON"), (None, "Consignment Note", None, "PERSON"), ("SLIP", "E-WAY BILL", None, "PERSON"),
    ("SLIP, INVOICE", "Gate pass", "SYN/2627/9999", "PERSON"),
    ("SLIP", "WEIGHBRIDGE SLIP", None, "GO"), ("SLIP", "PACKING LIST", OWN, "GO"), ("EMPTY", None, None, "GO"), (None, None, None, "GO"), ("OTHER", "Route map", None, "GO"),
])
def test_what_lies_behind_the_papers(kind, title, number, outcome):
    r = decide(GOOD, kind, title, number)
    assert r["outcome"] == outcome
    assert (seven.LABEL in r["flagged"]) == (outcome == "PERSON")


def test_the_supervisor_gets_the_truck():
    """The Review step of the supervisor opens when the value `sure` is not yes."""
    w = rc.case_values(GOOD, OLD, {}, True) | {"e13.page_kind": "LORRY", "e13.document_title": None, "e13.invoice_number": None}
    values = dict(w)
    for b in FLOW["blocks"]:
        for r in b.get("rules", []):
            if "key" in r:
                values[f"{b['id']}.{r['key']}"] = pg.evaluate(r["calc"], values)
    assert values["c1.sure"] != "yes"
