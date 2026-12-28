"""Chunks are the page's own text, also where they were cut: English and Hindi."""
import json
import re
import sqlite3
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "track2")]
from suite import chunks, quickfind  # noqa: E402
from suite.measure_chunks import broken, letters  # noqa: E402

EN = ("The price of steel fasteners is Rs 1,00,494.00 per lot from 10 December 2026. Freight under Rule 138 is Rs. 2,450.50 per tonne, "
      "i.e. more than before. Chlorine is 0.20 mg per litre. The truck MH 19 DA 2278 may wait 5 hours. ")
HI = ("स्टील फ़ास्टनर का मूल्य 10 दिसंबर 2026 से 1,00,494.00 रुपये होगा। सूरत से जलगाँव का भाड़ा 2,340 रुपये प्रति टन है। "
      "वाहन MH 19 DA 2278 पाँच घंटे तक प्रतीक्षा कर सकता है और क्षतिग्रस्त माल की सूचना ४८ घंटे में दी जाएगी। ")


@pytest.mark.parametrize("text", [EN * 4, HI * 4], ids=["english", "hindi"])
@pytest.mark.parametrize("size", [40, 60, 90, 130, 200, 333, 600])
def test_every_cut_keeps_words_amounts_and_dates_whole(text, size):
    page, cs = chunks.cut(text, size, size // 3)
    assert len(cs) > 1
    assert all(c.text == page[c.start:c.end] and not broken(page, c.start, c.end) for c in cs)
    held = [m.span() for m in chunks.WHOLE.finditer(page)]
    assert held and not [c for c in cs for a, b in held if a < c.start < b or a < c.end < b]
    got = set().union(*(range(c.start, c.end) for c in cs))
    assert not [i for i, x in enumerate(page) if not x.isspace() and i not in got]  # nothing is lost
    assert letters(page) == letters(text)


def test_a_hindi_letter_with_its_sign_is_never_divided_even_without_spaces():
    page, cs = chunks.cut("क्षत्रियोंकीर्ति" * 30, 50, 0)
    assert len(cs) > 5 and "".join(c.text for c in cs) == page
    assert not [c for c in cs if re.match("[\u093a-\u094f\u0900-\u0903\u200c\u200d]", c.text) or c.text[-1] in "\u094d\u200c\u200d"]


def test_a_table_row_is_one_chunk_with_the_heads_beside_it():
    page, cs = chunks.cut("## Fees\n\nPaid at the desk.\n\n| Item | Fee |\n|---|---|\n| Map | 1,080.00 |\n| नक्शा | 90 |\n\n## Rules\n\nNo smoking.")
    assert [(c.text, c.head) for c in cs] == [("Paid at the desk.", "Fees"), ("Map | 1,080.00", "Fees · Item | Fee"), ("नक्शा | 90", "Fees · Item | Fee"), ("No smoking.", "Rules")]
    assert all(page[c.start:c.end] == c.text for c in cs)


def test_the_line_shown_by_the_search_is_the_text_of_the_page():
    db = sqlite3.connect(":memory:")
    db.row_factory = sqlite3.Row
    db.execute("CREATE TABLE documents (id INTEGER PRIMARY KEY, name TEXT, state TEXT)")
    db.execute("INSERT INTO documents VALUES (1,'en','ready'), (2,'hi','ready')")
    quickfind.prepare(db)
    rows = lambda sql, args=(): [dict(r) for r in db.execute(sql, args)]  # noqa: E731
    for i, t in ((1, EN * 3), (2, HI * 3)):
        quickfind.put(db.execute, rows, i, quickfind.of_page(1, "text", t))
    for q, doc in (("fasteners", 1), ("tonne", 1), ("जलगाँव", 2), ("जलगांव", 2), ("फास्टनर", 2), ("फ़ास्टनर", 2), ("क्षतिग्रस्त", 2), ("दिसंबर", 2)):
        h = quickfind.find(rows, q)["hits"][0]
        assert h["doc"] == doc
        said = re.sub("[\u0001\u0002]", "", h["text"]).removeprefix("… ").removesuffix(" …")
        page = chunks.cut((EN if doc == 1 else HI) * 3)[0]
        assert said in page and not broken(page, page.find(said), page.find(said) + len(said))
        assert re.search("\u0001[^\u0002]*" + chunks.alike(q), chunks.alike(h["text"]))


def test_an_index_of_an_older_version_is_filled_again():
    db = sqlite3.connect(":memory:")
    db.execute("CREATE TABLE pieces (id INTEGER PRIMARY KEY, doc INTEGER, page INTEGER, what TEXT)")
    assert quickfind.prepare(db) and not quickfind.prepare(db)
    assert "head" in {r[1] for r in db.execute("PRAGMA table_info(pieces)")}


def test_the_measured_pages_have_no_wrong_cut(capsys):
    from suite import measure_chunks

    measure_chunks.main()
    assert capsys.readouterr().out.strip().endswith("nothing wrong")
    assert len(json.loads((measure_chunks.HOME / "truth.json").read_text(encoding="utf-8"))) == 4
