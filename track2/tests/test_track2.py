"""Tests without a model.  python -m pytest -q track2/tests"""
import json
import subprocess
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(HERE), str(HERE.parent)]
import benchmark_vidore as bv  # noqa: E402
import run_track2 as rt  # noqa: E402
from t2 import answer, reading, score, shelf, words  # noqa: E402
from t2.library import Library  # noqa: E402
from t2.model import Cache, Mock, NotCached, Patram  # noqa: E402

TRUTH = json.loads((rt.DATA / "truth.json").read_text(encoding="utf-8"))
QS = json.loads((rt.DATA / "questions.json").read_text(encoding="utf-8"))
COMPUTED = {"375", "3300", "13800", "34000", "5400"}  # answers that must be worked out from two printed numbers


# ---------------------------------------------------------------- the test set itself
def test_every_gold_answer_is_printed_on_its_gold_page():
    for q in QS:
        text = " ".join(TRUTH[p] for p in q["pages"])
        for group in q["must"]:
            ok = any(score.alternative_ok(a, text) for a in group)
            assert ok or group[0] in COMPUTED or "not allowed" in group, (q["id"], group)


def test_question_counts_and_split_by_document():
    dev, test = [q for q in QS if q["split"] == "dev"], [q for q in QS if q["split"] == "test"]
    assert (len(dev), len(test), sum(not q["must"] for q in test)) == (25, 100, 20)
    assert all(p.startswith("V") for q in dev for p in q["pages"]) and all(p.startswith("T") for q in test for p in q["pages"])
    assert len({q["question"] for q in QS}) == len(QS)


def test_pages_are_marked_synthetic():
    assert len(TRUTH) == 71 and all("SYNTHETIC SAMPLE" in t for t in TRUTH.values())


# ---------------------------------------------------------------- words, numbers, dates, scoring
def test_numbers_and_dates():
    assert words.numbers("Rs 1,20,000 and 7.50, ४५ days") == ["120000", "7.5", "45"]
    assert words.dates("by 31 October 2026 or June 5th") == {(31, 10), (5, 6)}
    assert words.dates("40 marks in 3 papers, July 2026") == set()


def test_numbers_said_in_words():
    assert {"4", "50", "2"} <= words.numbers_said("four books at half of the price") and "7" not in words.numbers_said("four")
    assert words.words("July 2026") == words.words("Jul 2026")


def test_scorer():
    q = lambda must, question="?": dict(must=must, question=question, pages=["T01-1"])
    assert score.correct(q([["3300"], ["9.00", "9 am"]]), "Rs 3,300, by 9.00 am")
    assert not score.correct(q([["3300"], ["9.00", "9 am"]]), "Rs 3,300")
    assert score.correct(q([["15 June"], ["30 September"]]), "Between 15 June and 30 September")
    assert not score.correct(q([["45"]]), "145")
    assert not score.correct(q([["45"]]), "7, 10, 15, 21, 30, 45")  # listing the table is no answer
    assert score.correct(q([]), None) and not score.correct(q([]), "Rs 50") and not score.correct(q([["5"]]), None)
    m = score.mark(q([["5"]]), "5 years", ["T01-1", "T02-1"])
    assert m["ok"] and not m["cite_ok"]  # a page of another circular is a wrong citation


def test_bootstrap_draws_whole_documents():
    rows = [(d, v) for d, v in (("a", 1), ("b", 0)) for _ in range(50)]
    lo, hi = score.bootstrap(rows, lambda s: sum(v for _, v in s) / len(s), lambda r: r[0])
    assert (lo, hi) == (0, 1)


# ---------------------------------------------------------------- cutting pages into pieces
HTML = """<h2>4. Rent</h2><table><style>.a{color:red}</style><tr><th rowspan="2">Hall</th><th colspan="2">Rent (Rs)</th></tr>
<tr><th>Weekday</th><th>Weekend</th></tr><tr><td>Lotus</td><td>5,500</td><td>7,800</td></tr><tr><td>Banyan</td><td>2,800</td><td>3,900</td></tr></table>"""


def test_table_rows_keep_their_heads():
    got = reading.pieces("html", words.no_style(HTML))
    assert "4. Rent  Hall: Lotus; Rent (Rs) Weekday: 5,500; Rent (Rs) Weekend: 7,800" in got and len(got) == 2
    md = reading.pieces("md", "## Fees\n\n| Item | Fee |\n|---|---|\n| Map | 80 |\n| Order | 10 |\n\nPaid at the desk.")
    assert any("Item: Map; Fee: 80" in p for p in md) and any("Paid at the desk" in p for p in md)
    js = reading.pieces("json", '{"title": "Fees", "rows": [{"item": "Map", "fee": 80}, {"item": "Order", "fee": 10}]}')
    assert any("item: Map; fee: 80" in p for p in js)


def test_no_style():
    assert words.no_style('<style>.x{a:b}</style><td class="x" rowspan="2" style="z">1</td>') == '<td rowspan="2">1</td>'


# ---------------------------------------------------------------- the check in code
PAGE = {"T06-2": "Lotus Hall 250 5,500 7,800. Registered self-help groups pay 60 per cent of the rent on weekdays."}


@pytest.mark.parametrize("ans,ev,ok", [
    ("Rs 5,500", "Lotus Hall 250 5,500", True),
    ("Rs 5,800", "Lotus Hall 250 5,500", False),  # number not on the page
    ("Rs 3,300", "5,500 ... pay 60 per cent of the rent", False),  # a sum done by the model itself is not accepted
    ("Rs 5,500", "Mango Hall costs money every single day", False),  # quote is not on the page
    ("Rs 5,500", "", False)])
def test_check(ans, ev, ok):
    r = dict(answer=ans, cited=["T06-2"], evidence=ev)
    assert (answer.check("What is the rent?", r, PAGE) == "") is ok


def test_sums_are_done_by_code():
    r = answer.parse('{"answer": "Rs 9,999", "calculation": "5,500 * 60 / 100", "pages": [1], "evidence": "pay 60 per cent"}', ["T06-2"])
    assert r["answer"] == "Rs 3,300" and r["used"] == ["5500", "60", "100"] and answer.check("?", r, PAGE) == ""
    r = answer.parse('{"answer": "Rs 1", "calculation": "5,900 * 2", "pages": [1], "evidence": "Lotus Hall"}', ["T06-2"])
    assert "5900" in answer.check("?", r, PAGE)
    assert answer.calculate("__import__('os')") is None and answer.calculate("45") is None and answer.calculate("1/0 + 2") is None


def test_wrong_page_number_is_repaired():
    pages = PAGE | {"T06-3": "The balance is returned within 12 working days."}
    r = dict(answer="12 working days", cited=["T06-2"], evidence="returned within 12 working days")
    assert answer.repair_citation(r, pages)["cited"] == ["T06-3"]
    assert answer.repair_citation(r | dict(evidence="something else entirely"), pages)["cited"] == ["T06-2"]


def test_two_views_must_agree():
    assert answer.agree("4 books", "four")
    assert answer.agree("Rs 5,250 per year", "5250") and not answer.agree("Rs 5,250", "Rs 4,800")
    assert answer.agree("Sleeper class", "sleeper") and not answer.agree("Riverside", "Mill Road")


def test_parse_answers():
    p = lambda t: answer.parse(t, ["a", "b", "c"])
    assert p('```json\n{"answer": "45", "pages": [2], "evidence": "Fee 45"}\n```') == dict(answer="45", cited=["b"], evidence="Fee 45")
    assert p('{"answer": null, "pages": [], "evidence": null}')["answer"] is None
    assert p("The page does not give this information.")["answer"] is None
    assert p('{"answer": "Not allowed", "pages": [1], "evidence": "x"}')["answer"] == "Not allowed"
    assert p('{"answer": "5", "pages": [9], "evidence": "x"}')["cited"] == []


def test_two_questions_in_one():
    class L:
        english = staticmethod(lambda q: q["question"])
    a = answer.Answerer(L, {}, "md", steps=True)
    got = a.parts(dict(question="What is the deposit now, and how soon is it returned?"))
    assert got == ["What is the deposit now?", "How soon is it returned? (This follows the question: What is the deposit now?)"]
    assert len(a.parts(dict(question="What is the charge for electricity and water?"))) == 1


# ---------------------------------------------------------------- any folder as a library, with Hindi pages
def test_numbers_in_hindi_and_english_words():
    assert {"50", "50000"} <= words.hindi_numbers("पचास हजार रुपये")
    assert words.word_pairs("within twenty-four hours") == {"24"} and words.word_pairs("twenty hours") == set()


def test_a_folder_of_pictures_becomes_pages(tmp_path):
    from PIL import Image

    (tmp_path / "pdf").mkdir()
    pages = [Image.new("RGB", (200, 300), c) for c in ("white", "grey")]
    pages[0].save(tmp_path / "pdf" / "two.pdf", save_all=True, append_images=pages[1:])
    pages[0].save(tmp_path / "pdf" / "scan.png")
    (tmp_path / "pdf" / "note.txt").write_text("no")
    assert shelf.pages_of(tmp_path) == [dict(id="scan", pages=["scan-1"]), dict(id="two", pages=["two-1", "two-2"])]
    assert (tmp_path / "pages" / "two-2.jpg").exists()


class HindiPage(Mock):
    """One Hindi page. Patram's answer to the text and to the look at the page can be set."""
    page, said, seen = "ई-वे बिल को चौबीस घंटे के भीतर रद्द किया जा सकता है। " * 12, "", ""

    def ask(self, images, prompt, max_tokens=1536, note=None):
        kind = (note or {}).get("kind")
        text = {"answer": self.said, "look": self.seen, "translation": "It can be cancelled within 24 hours."}.get(kind)
        return dict(text=text if text is not None else "{}" if kind in ("keys", "card") else self.page, seconds=0)


@pytest.mark.parametrize("answer_, formula, seen, right", [("24 घंटे", None, "चौबीस घंटे", "24 घंटे"), ("24 घंटे", None, "72 घंटे", None), ("31 days", "1 + 30", "31", None)])
def test_hindi_page_two_looks_must_agree_and_no_sums(tmp_path, answer_, formula, seen, right):
    from PIL import Image

    Image.new("RGB", (50, 50)).save(tmp_path / "x-1.jpg")
    m = HindiPage({}, [])
    m.said = json.dumps(dict(answer=answer_, calculation=formula, pages=[1], evidence="ई-वे बिल को चौबीस घंटे के भीतर रद्द किया जा सकता है"), ensure_ascii=False)
    m.seen = seen
    lib = shelf.Shelf([dict(id="x", pages=["x-1"])], tmp_path, m, Cache(tmp_path / "c.jsonl"))
    system = {**rt.SYSTEMS[next(n for n in rt.SYSTEMS if n.startswith("K."))]}
    r = shelf.ShelfAnswerer(lib, **system)(dict(id="q", question="ई-वे बिल कितने घंटे में रद्द हो सकता है?", lang="hi"))
    assert lib.hindi("x-1") and r["answer"] == right


# ---------------------------------------------------------------- library: versions, index, cache
class Cards(Mock):
    """Two versions, a corrigendum, and one circular that claims to replace something unknown."""

    def ask(self, images, prompt, max_tokens=1536, note=None):
        card = {"T04-1": ("FEE/02/2025", None, None), "T05-1": ("FEE/01/2026", "FEE/02/2025", None), "T06-1": ("HALL/04/2025", None, None),
                "T07-1": ("HALL/04/2025-C1", None, "HALL/04/2025"), "T08-1": ("WTR/08/2025", "WTR/99/1999", None)}
        if (note or {}).get("kind") == "keys":
            n, a, b = card[note["page"]]
            return dict(text=json.dumps(dict(document_number=n, title=n, replaces_document_number=a, corrects_document_number=b)), seconds=0)
        return super().ask(images, prompt, max_tokens, note)


@pytest.fixture
def lib(tmp_path):
    docs = [d for d in rt.load("test")[0] if d["id"] in ("T04", "T05", "T06", "T07", "T08")]
    return Library(docs, rt.DATA / "pages", Cards(TRUTH, QS), Cache(tmp_path / "c.jsonl"))


def test_current_version_and_corrigendum(lib):
    assert lib.current("fee for an income certificate", ["T04-1", "T08-1"]) == ["T05-1", "T08-1"]
    assert lib.current("fee under Order FEE/02/2025", ["T05-1", "T04-1"])[0] == "T04-1"
    assert lib.current("how early can a hall be booked", ["T06-1"]) == ["T07-1", "T06-1"]
    assert lib.current("rule 2 of HALL/04/2025-C1", ["T06-1", "T07-1"])[0] == "T07-1"


def test_search_finds_devanagari_and_english(lib):
    assert lib.search("legal heir certificate fee", "md", "page")[0] in ("T04-1", "T05-1")
    assert words.index_text("आय प्रमाण").startswith("hi")


def test_cache_survives_a_cut_line_and_offline_mode_never_calls(tmp_path):
    f = tmp_path / "c.jsonl"
    Cache(f).put(dict(key="k", text="x", seconds=1))
    with f.open("a", encoding="utf-8") as h:
        h.write('{"key": "half')
    assert list(Cache(f).rows) == ["k"]
    with pytest.raises(NotCached):
        Patram(Cache(f), online=False).ask([], "anything")


def test_elements_are_found_on_worn_pages():
    pytest.importorskip("cv2")
    kinds = lambda p: [e["kind"] for e in reading.find_elements(rt.DATA / "pages" / f"{p}.jpg")]
    assert kinds("V02-2") == ["table"] and kinds("V04-2") == ["chart"] and kinds("V06-2") == []


# ---------------------------------------------------------------- the public benchmark loader, on a tiny hand-made copy
def test_vidore_loader(tmp_path):
    import duckdb

    for d in ("queries", "qrels"):
        (tmp_path / d).mkdir()
    (tmp_path / "corpus_ids.json").write_text(json.dumps({"0": ["repA", 0], "1": ["repA", 1], "2": ["repB", 0], "3": ["other", 0]}))
    con = duckdb.connect()
    con.execute("COPY (SELECT * FROM (VALUES (1, 'q one', 'english', 'a'), (2, 'q deux', 'french', 'a'), (3, 'q three', 'english', 'a')) "
                f"t(query_id, query, language, answer)) TO '{(tmp_path / 'queries/test-00000-of-00001.parquet').as_posix()}' (FORMAT parquet)")
    con.execute("COPY (SELECT * FROM (VALUES (1, 1, 2), (1, 2, 1), (3, 3, 2), (3, 0, 1)) t(query_id, corpus_id, score)) "
                f"TO '{(tmp_path / 'qrels/test-00000-of-00001.parquet').as_posix()}' (FORMAT parquet)")
    docs, qs = bv.load(tmp_path, wanted=["repA", "repB"])
    assert [d["pages"] for d in docs] == [["H01-1", "H01-2"], ["H02-1"]]
    assert [(q["id"], q["grade"]) for q in qs] == [("hr1", {"H01-2": 2, "H02-1": 1})]  # French and out-of-sample questions are left out
    assert bv.ndcg({"a": 2, "b": 1}, ["a", "b"]) == 1 and 0 < bv.ndcg({"a": 2, "b": 1}, ["b", "x", "a"]) < 1


def test_download_needs_approval(tmp_path):
    r = subprocess.run([sys.executable, str(HERE / "benchmark_vidore.py"), "--download", "--root", str(tmp_path / "x")], capture_output=True, text=True)
    assert r.returncode != 0 and "Nothing was fetched" in r.stderr and not (tmp_path / "x").exists()


def test_equal_scores_keep_a_fixed_order():
    from t2.library import Bm25

    for _ in range(5):
        ix = Bm25()
        for p in ("T03-1", "T01-1", "T02-1"):
            ix.add(p, "fee for the residence certificate is 45 rupees at the counter")
        ix.add("T09-1", "water")
        assert [p for p, _ in ix.search("residence certificate fee counter")] == ["T01-1", "T02-1", "T03-1"]
