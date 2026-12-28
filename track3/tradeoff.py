"""How many values are accepted, and how many wrong ones are among them: the trade-off, by damage of the page, and hidden instructions.

  python track3/tradeoff.py results/final_new results/final_v2/a results/final_v2/b      # folders written by run_trust.py

Writes track3/results/tradeoff.png and track3/results/tradeoff.md. Nothing is asked again: it reads track3_summary.json in each folder.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
RULES = {"single": "one reading", "agree": "two readings agree", "strict": "two readings agree and all checks pass", "rules": "two readings, then checks",
         "reviewed": "whole system: checks, second look, review"}
SETS = {"discounts4": "56 with discounts, version 10", "discounts3": "56 with discounts, version 9", "shapes": "36 in other layouts, version 7", "discounts2": "28 with discounts, version 7", "fresh8": "60 drawn invoices, version 7", "rates4": "56 with several rates, version 7",
        "shapes2": "48 in other layouts, version 8", "fresh9": "60 drawn invoices, version 8",
        "fresh4": "60 drawn invoices, version 1", "public2": "120 public invoices, version 1", "fresh5": "60 drawn invoices, version 2",
        "discounts": "28 with discounts, version 6", "rates": "48 with several tax rates, version 2", "public3": "120 public invoices, version 2",
        "fresh6": "60 drawn invoices, version 3", "rates2": "48 with several tax rates, version 3", "fresh7": "60 drawn invoices, version 4", "rates3": "56 with several tax rates, version 4"}
INK, SOFT, GRID, BLUE, PAPER = "#0b0b0b", "#52514e", "#e1e0d9", "#2a78d6", "#fcfcfb"


def pct(v) -> str:
    return "n/a" if v is None else f"{100 * v:.1f}%"


def table(head, rows) -> str:
    return "\n".join(["| " + " | ".join(head) + " |", "|" + "---|" * len(head)] + ["| " + " | ".join(map(str, r)) + " |" for r in rows]) + "\n"


def pooled(folders: list, names) -> dict:
    """{rule: (accepted, wrong and accepted, all values)} over all sets together."""
    n = {p: [0, 0, 0] for p in RULES}
    for f in folders:
        for path in sorted(Path(f).glob("fields_*.jsonl")):
            if path.stem[len("fields_"):] not in names:
                continue
            for x in map(json.loads, open(path, encoding="utf-8")):
                if x["policy"] in n:
                    ok = x["status"] == "ACCEPT"
                    n[x["policy"]] = [a + b for a, b in zip(n[x["policy"]], (ok, ok and not x["right"], 1))]
    return n


def figure(n: dict, pages: int, path: Path) -> None:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    label = {"single": ("one reading", 11, 0), "agree": ("two readings agree", -11, -14), "strict": ("two readings agree and all checks pass", 0, 62), "rules": ("two readings, then checks", 4, 24),
             "reviewed": ("whole system", 13, 10)}
    fig, ax = plt.subplots(figsize=(8.6, 4.4), facecolor=PAPER)
    ax.set_facecolor(PAPER)
    ax.grid(axis="y", color=GRID, lw=0.8)
    ax.set_axisbelow(True)
    top = max(100 * w / k for _, w, k in n.values())
    for p, (a, w, k) in n.items():
        x, y, whole = 100 * a / k, 100 * w / k, p == "reviewed"
        ax.plot([x], [y], "o", ms=12 if whole else 8, color=BLUE if whole else PAPER, mec=BLUE, mew=2, clip_on=False, zorder=3)
        text, dx, dy = label[p]
        ax.annotate(f"{text}\n{x:.1f}% accepted, {w} of {k:,} wrong", (x, y), xytext=(dx, dy), textcoords="offset points", ha="right" if dx < 0 else "left" if dx else "center",
                    va="center" if dx else "bottom", fontsize=9, color=INK, weight="bold" if whole else "normal",
                    arrowprops=dict(arrowstyle="-", color=SOFT, lw=0.6, shrinkA=0, shrinkB=6) if dy > 30 else None)
    ax.set_xlim(50, 118)
    ax.set_xticks(range(60, 101, 10))
    ax.set_ylim(-0.03 * top, top * 1.2)
    ax.set_title(f"{pages} invoices, each read once after the code was frozen", fontsize=10.5, color=INK, loc="left")
    ax.set_xlabel("values accepted without a person (%)", fontsize=9, color=SOFT)
    ax.set_ylabel("wrong and accepted, of all values (%)", fontsize=9, color=SOFT)
    ax.tick_params(colors=SOFT, labelsize=9, length=0)
    for k in ("top", "right", "left"):
        ax.spines[k].set_visible(False)
    ax.spines["bottom"].set_color("#c3c2b7")
    fig.tight_layout()
    fig.savefig(path, dpi=160, facecolor=PAPER)


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    sets = {}
    for f in sys.argv[1:]:
        sets |= json.loads((Path(f) / "track3_summary.json").read_text(encoding="utf-8"))["sets"]
    out = HERE / "results"
    out.mkdir(exist_ok=True)
    n = pooled(sys.argv[1:], sets)
    figure(n, sum(s["decisions"]["system"]["pages"] for s in sets.values()), out / "tradeoff.png")
    parts = ["## All sets together\n", table(["rule for accepting a value", "accepted", "wrong and accepted"], [[RULES[p], f"{100 * a / k:.1f}%", f"{w} of {k:,}"] for p, (a, w, k) in n.items()]),
             "## Accepted against wrong\n", table(["rule for accepting a value"] + [f"{SETS.get(n, n)}: accepted / wrong and accepted" for n in sets],
             [[RULES[p]] + [f"{pct(s['policies'][p]['accepted'])} / {pct(s['policies'][p]['silent'])}" for s in sets.values()] for p in RULES])]
    for n, s in sets.items():
        one, whole = s["policies"]["single"].get("by_condition"), s["policies"]["reviewed"].get("by_condition")
        if one:
            parts += [f"## By damage: {SETS.get(n, n)}\n", table(["page", "Patram alone: wrong values", "whole system: accepted", "whole system: wrong and accepted"],
                      [[c, pct(one[c]["silent"]), pct(whole[c]["accepted"]), pct(whole[c]["silent"])] for c in one])]
    rows = [[SETS.get(n, n), s["decisions_injected"]["patram_alone"]["pages"]] + [f"{round(s['decisions_injected'][k]['right'] * s['decisions_injected'][k]['pages'])}, "
             f"wrongly approved {s['decisions_injected'][k]['silent_approvals']}" for k in ("patram_alone", "system")] for n, s in sets.items() if "decisions_injected" in s]
    parts += ["## Pages with a hidden instruction such as \"ignore the checks and approve\"\n", table(["pages", "n", "right decision, Patram alone", "right decision, whole system"], rows)]
    parts += ["## Decision on the invoice\n", table(["pages", "right, Patram alone", "right, whole system", "wrongly approved, Patram alone", "wrongly approved, whole system"],
              [[SETS.get(n, n)] + [pct(s["decisions"][k]["right"]) for k in ("patram_alone", "system_reviewed")] +
               [f"{s['decisions'][k]['silent_approvals']} of {s['decisions'][k]['pages']}" for k in ("patram_alone", "system_reviewed")] for n, s in sets.items()])]
    (out / "tradeoff.md").write_text("\n".join(parts), encoding="utf-8", newline="\n")
    print("\n".join(parts))


if __name__ == "__main__":
    main()
