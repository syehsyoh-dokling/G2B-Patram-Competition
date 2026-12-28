"""Write workflow_note.json: workflow.json, unchanged, plus one Chat block in which Patram writes the note for the gate clerk.

The Playground has no repair engine and no code that checks a text, so its note only puts the result of the rules into words.
The full step (repair engine, checked note) is explain.py. The decision never depends on the note.
"""
import copy
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
w = json.loads((HERE / "workflow.json").read_text(encoding="utf-8"))
new = copy.deepcopy(w)
title = {b["id"]: b["title"] for b in w["blocks"]}
stop = copy.deepcopy(next(b for b in w["blocks"] if b["id"] == "p1")["when"])
note = {"id": "n1", "type": "ask", "title": "Note for the gate clerk", "doc": "d1", "pages": {"mode": "first", "list": ""}, "useEarlier": True, "when": stop, "after": ["c2"],
        "prompt": f"The checking rules stopped this truck. Their result: {{{{{title['c2']}}}}}\n\nWrite a short note for the gate clerk, at most 60 words: the truck is on HOLD, "
                  "which values do not agree and on which paper each one stands. Use only the values and the result above. Do not decide again and do not say that the truck may leave."}
new["blocks"].insert(next(i for i, b in enumerate(new["blocks"]) if b["id"] == "p1"), note)
new |= {"id": "dispatch1note", "name": w["name"] + ", with a note"}
assert [b for b in new["blocks"] if b["id"] != "n1"] == w["blocks"]
(HERE / "workflow_note.json").write_text(json.dumps(new, indent=1, ensure_ascii=False), encoding="utf-8", newline="\n")
print("workflow_note.json:", len(new["blocks"]), "blocks")
