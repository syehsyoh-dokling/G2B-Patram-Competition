"""The last step of the invoice module: Patram puts the result of the checks into words, and code checks the words (engines/say.py).

The decision and the findings come from track3/ and are not touched here. Track 3 has a note of its own, written while Patram looks at
the page; it is not shown in the application, because its numbers can be right and its advice still wrong.
"""
from __future__ import annotations

import re

from engines.say import Said, say

DECISION = {"APPROVE": "Decision: APPROVE. All checks passed. The invoice may be paid.",
            "FLAG": "Decision: FLAG. Do not pay yet. The supplier has to correct the invoice.",
            "REVIEW": "Decision: REVIEW. Do not pay yet. A person must look at the original page."}
TASK = {"APPROVE": "Write one short sentence for the accounts clerk: the decision and why.",
        "FLAG": "Write a short note for the accounts clerk, in full sentences: do not pay yet, what is wrong, and that the supplier has to correct the invoice.",
        "REVIEW": "Write a short note for the accounts clerk, in full sentences: do not pay yet, and what a person must look at on the original page."}
PAY = r"(?<!not )(?<!cannot )(?<!not yet )\b(may|can|should|must) (now )?be (paid|approved)\b(?! (only|once|after|when|until))|\b(ready for payment|go ahead)\b"
WRONG = {"APPROVE": ((r"\b(do not|don't|not yet|must not|cannot) (pay|be paid)|a person must|supplier has to", "it contradicts the decision APPROVE"),),
         "FLAG": ((PAY, "it contradicts the decision FLAG"),), "REVIEW": ((PAY, "it contradicts the decision REVIEW"),)}
COMMON = ((r"\b(dear|regards)\b", "it is written like a letter"), (r"checking program|\bguess\b", "it speaks of the task"),
          (r"invoice total|total of the invoice", "it calls a sum the invoice total; use the names in the facts"),
          (r"\b(add|missing|remove|round it)\b", "it adds advice or a reason that is not in the facts"))
LISTED = {"Patram does not agree with this result: ": "Patram questioned the {} on its last look at the page.",
          "Not settled after reading again: ": "The {} is still not certain after reading again.",
          "Altered or covered on the page: ": "The {} looks altered or is covered on the page."}
QUESTIONED = next(iter(LISTED))
FIELD = r"supplier GSTIN|buyer GSTIN|invoice number|invoice date|place of supply|taxable value|grand total|round-off|document title|CGST|SGST|IGST"


def label(name: str) -> str:
    return {"cgst": "CGST", "sgst": "SGST", "igst": "IGST", "round_off": "round-off", "place_of_supply_state_code": "place of supply"}.get(name) or \
        name.removeprefix("the ").replace("_", " ").replace("gstin", "GSTIN")


def facts(outcome: str, findings: list[str]) -> list[str]:
    """The findings of track3/ in plain words. An error the rules found stands, whatever Patram questions; the page still lists both."""
    if outcome == "FLAG" and not all(f.startswith(QUESTIONED) for f in findings):
        findings = [f for f in findings if not f.startswith(QUESTIONED)]
    out = []
    for f in findings:
        start = next((k for k in LISTED if f.startswith(k)), None)
        if not start:
            out.append(re.sub(r"\b[a-z]+(_[a-z]+)+\b|\b[cis]gst\b", lambda m: label(m[0]), f))
            continue
        names, plain = [label(n) for n in f[len(start):-1].split(", ")], LISTED[start]
        if len(names) > 1:
            plain = plain.replace(" is still", " are still").replace("looks altered or is", "look altered or are")
        out.append(plain.format(" and the ".join(names)))
    return [DECISION[outcome], *out]


def note(ask, outcome: str, findings: list[str]) -> tuple[Said, list[str]]:
    f = facts(outcome, findings)
    body = " ".join(f[1:])
    must = list(dict.fromkeys(re.findall(r"\d[\d,]*\.\d\d", body)))
    if outcome == "REVIEW":  # the clerk has to know where to look
        must += [x for x in dict.fromkeys(re.findall(FIELD, body)) if x != "document title"]
    return say(ask, TASK[outcome], f, must if len(must) <= 4 else [], most_words=70,
               forbid=WRONG[outcome] + tuple(x for x in COMMON if not re.search(x[0], body.lower()))), f
