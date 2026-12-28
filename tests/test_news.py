"""News from outside about a truck number: no key, no model, no network."""
import json

import httpx
import pytest

from suite import news

PAGE = """<html><head><title>x</title><meta property="og:title" content="Two trucks, one number"><script>var a = "MH12AB9999"</script></head><body><nav>MH12AB8888</nav>
<p>Two trucks with the same number (MH 12 AB 1234) were seized on Monday.</p><p>A third truck, GJ-05-HK-7723, was let go.</p><script type="application/ld+json">{"datePublished": "2025-06-12T02:30:04+05:30"}</script></body></html>"""


def site(answer):
    return httpx.Client(transport=httpx.MockTransport(answer), follow_redirects=False)


def test_the_page_and_its_numbers():
    x = news.fetch("https://news.example/a", site(lambda r: httpx.Response(200, html=PAGE)), check=lambda u: None)
    assert (x["title"], x["date"], x["site"]) == ("Two trucks, one number", "2025-06-12", "news.example")
    assert news.named(x["text"]) == {"MH12AB1234": "MH 12 AB 1234", "GJ05HK7723": "GJ-05-HK-7723"}  # nothing out of a program or a menu


@pytest.mark.parametrize("url", ["http://example.com/a", "https://127.0.0.1/a", "https://localhost/a", "https://192.168.1.10/a", "https://u:p@example.com/a", "https://10.0.0.1:8443/", "file:///c:/x"])
def test_a_link_into_the_own_network_is_refused(url):
    with pytest.raises(news.NewsError):
        news.public(url)


def test_a_site_that_sends_the_program_inside_or_refuses_it():
    seen = []

    def check(url):
        seen.append(url)
        if "10.0.0.1" in url:
            raise news.NewsError("no")
    with pytest.raises(news.NewsError):
        news.fetch("https://a.example/", site(lambda r: httpx.Response(302, headers={"location": "https://10.0.0.1/x"})), check)
    assert seen[-1] == "https://10.0.0.1/x"  # every address on the way is looked at
    with pytest.raises(news.NewsError, match="403"):
        news.fetch("https://a.example/", site(lambda r: httpx.Response(403)), check)


def test_what_patram_says_has_to_stand_on_the_page():
    text = news.page(PAGE)["text"]
    good = json.dumps({"kind": "TWO TRUCKS", "sentence": "Two trucks with the same number (MH 12 AB 1234) were seized on Monday."})
    x = news.judge(good, "E", text, "MH12AB1234")
    assert x["kind"] == "TWO TRUCKS" and x["copied"]
    assert news.judge(good, "B", text, "MH12AB1234")["kind"] is None  # the two looks differ
    made_up = news.judge(good.replace("seized", "burnt"), "E", text, "MH12AB1234")
    assert not made_up["copied"] and "seized" in made_up["sentence"] and news.judge("[]", "", text, "MH12AB1234")["kind"] is None


def test_a_note_for_the_same_number_only_and_once(tmp_path, monkeypatch):
    monkeypatch.setattr(news, "of_rulings", list)
    w = news.Watch(tmp_path)
    ask = lambda prompt, n: "E" if n == 5 else json.dumps({"kind": "TWO TRUCKS", "sentence": "x"})  # noqa: E731
    w.add(ask, "https://news.example/a", "2026-12-26T10:00:00", lambda u: {"url": u, "site": "news.example", **news.page(PAGE)})
    silent = lambda prompt, n: ""  # noqa: E731
    assert w.compare(silent, "TX-000001", ["MH12AB1235"], "t") == []  # one digit differs
    n = w.compare(silent, "TX-000002", ["mh-12-ab-1234"], "t")
    assert len(n) == 1 and n[0]["by"] == "engine" and "two trucks carried the same number" in n[0]["text"] and "12 June 2025" in n[0]["text"]
    assert w.compare(silent, "TX-000002", ["MH12AB1234"], "t") == [] and len(w.notes("TX-000002")) == 1 and w.notes("TX-000001") == []
    assert w.looked(n[0]["id"], "chassis number compared", "t") and not w.looked(n[0]["id"], "again", "t")
    # a note that says more than the report is not shown
    bold = lambda prompt, n: "The report proves that MH12AB1234 is fake."  # noqa: E731
    assert w.compare(bold, "TX-000003", ["MH12AB1234"], "t")[0]["by"] == "engine"


def test_the_ruling_knows_which_number_was_the_wrong_one():
    got = {x["number"]: " ".join(news.facts(x["number"], x)) for x in news.of_rulings()}
    assert "right number of the truck; the e-way bill showed HR-46C-4623" in got["HR58C4623"] and "wrong number HR-46C-4623; the right one was HR-58C-4623" in got["HR46C4623"]


def test_the_saved_readings():
    assert news.count() == (3, 3)
    assert all(x["right"] for x in json.loads((news.CASES / "flow.json").read_text(encoding="utf-8"))["trucks"])
