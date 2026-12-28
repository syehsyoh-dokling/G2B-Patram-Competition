"""The comparison with Beancount: it agrees with right reports, and it notices wrong ones. Skipped when Beancount is not installed."""
import copy
import json
import sys
from datetime import date
from pathlib import Path

import pytest

pytest.importorskip("beancount")
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import crosscheck as C  # noqa: E402
import ledger as L  # noqa: E402

TODAY = date(2026, 12, 18)


def test_the_journal_of_the_trucks_and_invented_shops_agree():
    n, wrong = C.compare(json.loads(C.JOURNAL.read_text(encoding="utf-8")), TODAY)
    assert n > 50 and not wrong
    for seed in range(5):
        n, wrong = C.compare(C.invented(seed), TODAY)
        assert n > 300 and not wrong


@pytest.mark.parametrize("what", ["lost line", "one paisa", "entry left out", "wrong account"])
def test_a_journal_that_is_not_the_same_is_noticed(what):
    """Beancount gets the right journal, the reports a slightly wrong one."""
    v = C.invented(3)
    right, k = C.Books(v), next(k for k, x in v.items() if x["kind"] == "sale" and x["lines"][0][2] > 1)
    bad = copy.deepcopy(v)
    if what == "lost line":
        del bad[k]["lines"][0]
    elif what == "one paisa":
        bad[k]["lines"][0][2] = L.r2(bad[k]["lines"][0][2] + .01)
    elif what == "entry left out":
        del bad[k]
    else:
        bad[k]["lines"][0][0] = "Other expenses"
    assert C.compare(bad, TODAY, right)[1]


@pytest.mark.parametrize("name", ["stock_at", "sums"])
def test_a_mistake_in_the_program_is_noticed(monkeypatch, name):
    v, true = C.invented(3), getattr(L, name)
    if name == "stock_at":
        monkeypatch.setattr(L, name, lambda *a: (true(*a)[0] + 1, true(*a)[1]))
    else:
        monkeypatch.setattr(L, name, lambda x, a="", b="9999": true(x, a, b[:8] + "01" if len(b) == 10 else b))  # stops too early
    assert C.compare(v, TODAY)[1]


def test_an_entry_that_is_not_even_is_refused():
    v = C.invented(1)
    v["e0"]["lines"][0][2] += 5
    assert any("refuses" in x for x in C.compare(v, TODAY)[1])
