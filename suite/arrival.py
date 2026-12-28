"""Track 1 at the receiving gate. The papers are checked by the same workflow as in the Playground; the buyer adds the day of arrival.

track1/dispatch asks "may the truck leave the seller?". In this application the truck stands at the buyer's gate, so the question is
"may the goods be received?". The rules, the repair engine and the check of the words stay as they are (track1/dispatch is frozen);
added here: the words for the buyer, two checks with the day of arrival, and the number plate of the truck (suite/plate.py).
"""
from __future__ import annotations

import re
import sys
from datetime import date

from suite.common import ROOT

sys.path.insert(0, str(ROOT / "track1" / "dispatch"))
import explain  # noqa: E402
import repair  # noqa: E402
from suite import plate as gate  # noqa: E402
from engines.say import Said, say  # noqa: E402

LATE = "E-way bill still valid on the day of arrival"
EARLY = "Not arrived before the day of dispatch"
SENT_LATE = "Dispatched on or before the last valid day"  # the rule of the workflow: the bill had ended before the truck left
DECISION = {"GO": "Decision: GO. The goods may be received. The three papers agree.",
            "HOLD": "Decision: HOLD. The goods must not be received until the seller or the transporter has corrected the papers.",
            "PERSON": "Decision: a supervisor must look at the papers before the goods are received."}
RECEIVE = (r"(?<!not )(?<!cannot )\b(may|can|is allowed to|are allowed to|is cleared to|are cleared to) (now )?"
           r"(be (received|accepted|unloaded)|unload|enter|leave|go|proceed)\b(?! (only|once|after|when|until))")
WRONG = {"GO": ((r"\bhold\b|(must|may|can) ?not be (received|accepted|unloaded)", "it contradicts the decision GO"),),
         "HOLD": ((RECEIVE, "it contradicts the decision HOLD"), explain.WRONG["HOLD"][1]),
         "PERSON": ((RECEIVE, "it contradicts the decision PERSON"), *explain.WRONG["PERSON"][1:])}
TASK_GO = "Write one full sentence for the gate clerk: the three papers agree and the goods on this vehicle, with its number, may be received."
TASK_LATE = ("Write a short note for the gate clerk, in full sentences: the truck is on HOLD, everything that is wrong and on which paper it stands, "
             "and what has to be done, with who has to do it.")


def check(values: dict, checks: dict, arrived: date, plate: dict | None = None) -> dict:
    """The checks of the workflow plus the day of arrival and the number plate. A date counts only if both looks read the same; if not, the workflow has asked for a person already."""
    sure = explain.trusted(values)
    out = {"failed": list(checks["failed"]), "flagged": list(checks["flagged"])}
    if sure["e2.valid_until"] and arrived > sure["e2.valid_until"]:
        out["failed"].append(LATE)
    if sure["e3.dispatch_date"] and arrived < sure["e3.dispatch_date"]:
        out["flagged"].append(EARLY)
    truck = gate.check(plate, values)
    out["failed"] += truck["failed"]
    out["flagged"] += truck["flagged"]
    out["truck"] = {k: truck[k] for k in ("said", "right")}
    out["outcome"] = "HOLD" if out["failed"] else "PERSON" if out["flagged"] else "GO"
    return out


def late(values: dict, arrived: date) -> list[str]:
    """A bill ends at midnight and may be extended until 8 hours after its end (rule 138(10) of the CGST Rules)."""
    end = values["e2.valid_until"]
    todo = ("Repair needed: the transporter must extend the validity of the e-way bill on the portal. This is possible only until 8 hours after its end."
            if (arrived - end).days == 1 else
            "Repair needed: ask the seller for a new e-way bill. This one can no longer be extended, because more than 8 hours have passed since its end.")
    return [f"The truck arrived on {repair.day(arrived)}, but the e-way bill was valid only until {repair.day(end)}.", todo]


def facts(values: dict, res: dict, arrived: date) -> tuple[list[str], list[str], list[dict], bool]:
    """sentences for Patram, what the note must contain, the repairs, and whether the bill ended on the way"""
    own = {"failed": [x for x in res["failed"] if x not in (LATE, gate.OTHER)], "flagged": [x for x in res["flagged"] if x not in (EARLY, gate.OPEN)]}
    own["outcome"] = "HOLD" if own["failed"] else "PERSON" if own["flagged"] else "GO"
    ended = LATE in res["failed"] and SENT_LATE not in own["failed"]  # otherwise the older fault says it already
    said, must, fixes = explain.facts(values, own)
    truck = res.get("truck") or {"said": [], "right": None}
    fit = gate.choose(fixes, truck["right"])
    if fit != fixes:  # the truck itself shows which of the possible repairs is right
        fixes, must = fit, list(dict.fromkeys(str(s[k]) for s in fit[0]["steps"] for k in ("from", "to") if s["cell"].endswith("vehicle_number")))
        said = [x for x in said if not x.startswith(("Possible repair", "The papers cannot show"))] + [f"The number plate of the truck shows {truck['right']}.", gate.repair_line(fit[0])]
    said = said[1:] if own["outcome"] == res["outcome"] or own["outcome"] == "PERSON" else []
    must = must if own["outcome"] == res["outcome"] else []
    if ended:
        said = late(values, arrived) + said
        must = [repair.day(values["e2.valid_until"]), *must]
    if EARLY in res["flagged"] and res["outcome"] == "PERSON":
        said.append(f"The day of arrival was given as {repair.day(arrived)}, but the lorry receipt shows the dispatch date {repair.day(values['e3.dispatch_date'])}. "
                    "One of the two dates is wrong.")
    if truck["said"] and truck["said"][0] not in said and (gate.OTHER in res["failed"] or res["outcome"] == "PERSON"):
        said += truck["said"]
        must = must + ([truck["right"]] if gate.OTHER in res["failed"] and truck["right"] not in must else [])
    return [DECISION[res["outcome"]], *said], must, fixes, ended


def note(ask, values: dict, res: dict, arrived: date) -> tuple[Said, list[str], int]:
    f, must, fixes, ended = facts(values, res, arrived)
    o, one = res["outcome"], len(fixes) < 2
    task = TASK_GO if o == "GO" else explain.TASK[o] if o != "HOLD" else TASK_LATE if ended else explain.TASK["HOLD1" if one else "HOLD"]
    papers, order = explain.attribution(values), explain.turned(fixes)
    here = re.compile(rf"arrived on (the )?{re.escape(repair.day(arrived))}", re.I)  # the day of arrival stands on no paper
    truck = re.compile(r"number plate( of the truck)? (shows?|reads?|is) \S+", re.I)  # the number of the truck stands on no paper either
    said = say(ask, task, f, must, forbid=WRONG[o] + (explain.ONE if o == "HOLD" and one and not ended else ()), most_words=90,
               check=(lambda t: papers(truck.sub("truck", here.sub("arrived", t))) + order(t)) if o == "HOLD" else None)
    return said, f, len(fixes) + ended
