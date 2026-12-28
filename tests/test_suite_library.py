"""The library module in demo mode: saved answers only, no model."""
import importlib
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


@pytest.fixture(scope="module")
def lib(tmp_path_factory):
    with pytest.MonkeyPatch.context() as m:
        m.setenv("SUITE_MODE", "demo")
        m.setenv("SUITE_TOKEN", "")
        m.setenv("SUITE_DATA", str(tmp_path_factory.mktemp("library")))
        sys.modules.pop("suite.modules.library", None)
        yield TestClient(importlib.import_module("suite.modules.library").app)
        sys.modules.pop("suite.modules.library", None)


def ask(lib, question):
    return lib.post("/v1/records", json={"question": question})


def test_every_example_has_a_saved_answer(lib):
    examples = lib.get("/v1/examples").json()
    assert len(examples) == 9
    got = [ask(lib, q) for q in examples]
    assert [r.status_code for r in got] == [201] * 9
    results = [r.json()["result"] for r in got]
    assert sum(x["answer"] is None for x in results) == 1
    assert all(x["sources"] for x in results if x["answer"])
    assert len(lib.get("/v1/records").json()) == 9


def test_the_fee_now_in_force_is_given(lib):
    x = ask(lib, "What is the present fee for an income certificate?").json()["result"]
    assert "45" in x["answer"] and x["sources"][0]["number"] == "FEE/01/2026"
    assert lib.get("/v1/pages/" + x["sources"][0]["page_id"]).headers["content-type"] == "image/jpeg"


def test_new_question_in_demo_is_refused_openly(lib):
    before = len(lib.get("/v1/records").json())
    assert ask(lib, "How many bridges are there in the whole district today?").status_code == 404
    assert len(lib.get("/v1/records").json()) == before


def test_page_names_are_checked(lib):
    assert lib.get("/v1/pages/..%2F..%2Fquestions").status_code == 404


def test_the_papers_of_a_truck_do_not_block_the_demo(lib):
    """The demo has no saved answers about them, so its own questions must not search in them."""
    module = sys.modules["suite.modules.library"]
    before = module.store.rows("SELECT MAX(id) AS i FROM documents")[0]["i"] or 0
    module.store.run("INSERT INTO documents (name, sha, way, origin, added, pages, state) VALUES ('Trips/TX-1/1 Tax invoice.png', 'x', 'trip', '', '2026-12-18', 1, 'ready')")
    try:
        assert module.own("What is the present fee for an income certificate?") is None
    finally:
        module.store.run("DELETE FROM documents WHERE id>?", (before,))


def test_bars_are_drawn_although_the_page_forbids_inline_style():
    """The security policy blocks a style attribute; the helper of both pages has to set it through the object."""
    root = Path(__file__).resolve().parents[1]
    for f in ("suite/static/app.js", "track4/static/app.js"):
        assert 'k === "style") e.style.cssText = v' in (root / f).read_text(encoding="utf-8"), f


def test_the_examples_for_the_menu(lib):
    """One question in English and one in Hindi for each page, each page name as it stands in the menu."""
    import html
    import json
    import re

    root = Path(__file__).resolve().parents[1] / "suite"
    page, menus = html.unescape((root / "static" / "index.html").read_text(encoding="utf-8")), json.loads((root / "samples" / "archive" / "menus.json").read_text(encoding="utf-8"))
    for m in menus:
        assert re.search(re.escape(m["menu"]) + r"\s*<", page), m["menu"]
        assert [bool(re.search("[\u0900-\u097f]", x["q"])) for x in m["ask"]] == [False, True]
    assert [x["menu"] for x in lib.get("/v1/examples/menus").json()] == [m["menu"] for m in menus]  # the demo offers them before the sample archive is there


def test_an_example_of_the_menu_brings_the_sample_archive_along(tmp_path_factory):
    """In an empty demo, typed without the question mark and with other capital letters."""
    with pytest.MonkeyPatch.context() as m:
        m.setenv("SUITE_MODE", "demo")
        m.setenv("SUITE_TOKEN", "")
        m.setenv("SUITE_DATA", str(tmp_path_factory.mktemp("empty")))
        sys.modules.pop("suite.modules.library", None)
        with TestClient(importlib.import_module("suite.modules.library").app) as c:
            x = ask(c, " within how many days after the goods were accepted does the buyer pay")
            assert x.status_code == 201 and "30" in x.json()["result"]["answer"] and x.json()["result"]["sources"][0]["file"].endswith("KS-TW-2026-04.pdf")
            assert "18:15" in ask(c, "गेट 2 पर ट्रकों से माल कितने बजे तक उतारा जाता है").json()["result"]["answer"]
        sys.modules.pop("suite.modules.library", None)


def test_the_questions_about_a_truck_are_understood_in_both_languages():
    from suite import words
    from suite.modules import library

    want = ["valid_until", "vehicle_number", "grand_total"]
    for k in (1, 2):
        assert [words.one_value(x[k].format(n="SYN/26-27/7267")) for x in library.OF_A_TRUCK] == [("SYN/26-27/7267", w) for w in want]


def test_a_long_question_is_shown_in_full(tmp_path):
    from suite.common import Records

    q = "What does Sagar Goods Carriers charge for one tonne from Madhya Pradesh to Gujarat?"
    db = Records(tmp_path)
    assert len(q) > 80 and db.one(db.add(q, []))["name"] == q
    assert len(db.one(db.add("x" * 200, [b"a page"]))["name"]) == 80  # the name of a file stays short
    db.db.close()
