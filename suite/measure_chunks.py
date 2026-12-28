"""Is what the search shows the text of the page, also at the places where it was cut? English and Hindi, checked by rules that do not use suite/chunks.py.

  python suite/measure_chunks.py             # from saved readings: no key, no model
  python suite/measure_chunks.py --draw      # draws the four Hindi pages again (needs Edge) and writes down their text
  python suite/measure_chunks.py --read      # lets Patram read them (needs a key)

A  each chunk against the text of its page as Patram read it: the same letters? was a word, a number, an amount or a date cut? was text lost?
B  each hit of the quick search: is the line that is shown a stretch of that page, and does it begin and end between two words?
C  each cut against the printed original (71 English pages and 4 Hindi pages whose text we wrote ourselves): do the three words before and the three after stand there side by side?
   A "no" is a word that Patram read otherwise, or its own description of a chart; not a wrong cut.
D  the same with chunks of 120 letters instead of 600: many more cuts
"""
from __future__ import annotations

import html
import json
import random
import re
import sqlite3
import sys
import unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "track2"), str(ROOT)]
from suite import chunks, quickfind  # noqa: E402
from t2 import reading  # noqa: E402
from t2.model import Cache, NotCached, Patram  # noqa: E402

HOME = ROOT / "suite" / "chunk_cases"
HINDI = [
    [("h", "ताप्ती होलसेल, सूरत"), ("p", "परिपत्र क्रमांक TW/GATE/27, दिनांक 5 दिसंबर 2026"), ("h", "गोदाम में माल उतारने के नियम"),
     ("p", "यह परिपत्र उन सभी परिवहन कंपनियों, आपूर्तिकर्ताओं और वाहन चालकों पर लागू होता है जो सूरत स्थित हमारे गोदाम में माल पहुँचाते हैं। गेट सोमवार से शनिवार तक सुबह 7:30 बजे से शाम 6:15 बजे तक खुला रहता है। इस समय के बाद आने वाले वाहन अगले कार्य दिवस तक प्रतीक्षा करेंगे और इसके लिए कोई अतिरिक्त भुगतान नहीं किया जाएगा।"),
     ("p", "प्रत्येक वाहन के साथ कर बीजक, ई-वे बिल और लॉरी रसीद की मूल प्रति होना आवश्यक है। यदि इनमें से किसी भी दस्तावेज़ पर वाहन संख्या अलग हो, तो वाहन को रोका जाएगा और आपूर्तिकर्ता से संपर्क किया जाएगा। उदाहरण के लिए, यदि ई-वे बिल पर MH 19 DA 2278 लिखा है और रसीद पर कोई दूसरी संख्या, तो माल नहीं उतारा जाएगा।"),
     ("p", "जो वाहन पाँच घंटे से अधिक प्रतीक्षा करता है, उसे हर अगले घंटे के लिए 1,150 रुपये दिए जाएँगे। यह राशि परिवहन कंपनी के मासिक बिल में जोड़ी जाएगी और 30 दिनों के भीतर चुकाई जाएगी।")],
    [("h", "भाड़ा और डीज़ल"), ("p", "डीज़ल का मूल्य बढ़ने के कारण 10 दिसंबर 2026 से भाड़े की दरें बदली जा रही हैं। सूरत से जलगाँव का भाड़ा 2,340 रुपये प्रति टन होगा, जो पहले 2,210 रुपये प्रति टन था। सूरत से पुणे का भाड़ा 1,965 रुपये प्रति टन और सूरत से नासिक का भाड़ा 1,310 रुपये प्रति टन रहेगा। इन दरों में लदाई शामिल है, लेकिन टोल शामिल नहीं है।"),
     ("p", "यदि किसी एक यात्रा का कुल भाड़ा 1,25,000 रुपये से अधिक हो, तो परिवहन कंपनी को यात्रा शुरू होने से पहले लिखित स्वीकृति लेनी होगी, जिसमें वाहन संख्या, चालक का नाम, माल का विवरण, अनुमानित दूरी, पहुँचने की तारीख और दोनों पक्षों के हस्ताक्षर हों, और इस स्वीकृति की एक प्रति गोदाम के कार्यालय में, दूसरी प्रति लेखा विभाग में तथा तीसरी प्रति चालक के पास पूरी यात्रा के दौरान रखी जाएगी ताकि रास्ते में किसी भी जाँच के समय उसे तुरंत दिखाया जा सके और माल की ज़िम्मेदारी को लेकर बाद में कोई विवाद न हो, चाहे माल एक ही वाहन में भेजा गया हो या रास्ते में किसी दूसरे वाहन पर चढ़ाया गया हो।"),
     ("p", "डीज़ल का मूल्य 5 प्रतिशत से कम बदलने पर भाड़ा नहीं बदलेगा। इससे अधिक बदलाव होने पर नई दरें अगले महीने की पहली तारीख से लागू होंगी।")],
    [("h", "टूटा या कम माल"), ("p", "माल उतारते समय हर पैकेट गिना जाएगा और उसकी स्थिति देखी जाएगी। टूटे हुए या भीगे हुए पैकेट की सूचना 48 घंटे के भीतर फ़ोटो के साथ आपूर्तिकर्ता को दी जाएगी। आपूर्तिकर्ता ऐसे पैकेट बिना किसी शुल्क के बदलेगा, और बदले हुए माल का भाड़ा भी वही देगा।"),
     ("p", "यदि बीजक में लिखी संख्या से कम पैकेट मिलते हैं, तो केवल मिले हुए पैकेटों का भुगतान होगा। उदाहरण: बीजक में स्टील फ़ास्टनर के 80 पैकेट हैं और 76 पैकेट मिले, तो भुगतान 76 पैकेटों का, यानी 2,51,836.64 रुपये और उस पर 18 प्रतिशत कर का होगा। शेष राशि के लिए आपूर्तिकर्ता को क्रेडिट नोट देना होगा।"),
     ("p", "देर से पहुँचने वाले माल पर हर पूरे सप्ताह के लिए उसके मूल्य का 1.5 प्रतिशत काटा जाएगा, लेकिन कुल कटौती 6 प्रतिशत से अधिक नहीं होगी। बाढ़, हड़ताल या सरकारी आदेश से हुई देरी पर कोई कटौती नहीं होगी, यदि इसकी सूचना उसी दिन दी गई हो।")],
    [("h", "भुगतान और बैंक खाता"), ("p", "भुगतान माल स्वीकार होने के 30 दिनों के भीतर किया जाएगा। भुगतान केवल उसी बैंक खाते में होगा जो हमारे पास पहले से दर्ज है। यदि किसी बीजक पर नया खाता लिखा हो, तो भुगतान रोक दिया जाएगा और पहले से ज्ञात फ़ोन नंबर पर आपूर्तिकर्ता से पुष्टि की जाएगी।"),
     ("p", "मूल्य में कोई भी बदलाव लिखित सूचना से ही मान्य होगा, और यह सूचना लागू होने की तारीख से कम से कम सात दिन पहले पहुँचनी चाहिए। बिना सूचना के बढ़ाए गए मूल्य का भुगतान नहीं किया जाएगा। पुराने अनुबंध की दरें 31 मार्च 2027 तक मान्य हैं।"),
     ("p", "इस परिपत्र से जुड़े प्रश्न गोदाम कार्यालय में सुबह 10 बजे से दोपहर 1 बजे तक पूछे जा सकते हैं। यह परिपत्र 5 दिसंबर 2026 से लागू है और पिछले परिपत्र TW/GATE/14 की जगह लेता है।"), ("p", "प्रबंधक, ताप्ती होलसेल (काल्पनिक)")],
]
MONTH = r"(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)|जनवरी|फरवरी|मार्च|अप्रैल|मई|जून|जुलाई|अगस्त|सितंबर|अक्टूबर|नवंबर|दिसंबर"
UNIT = r"(?i)(रुपये|रुपए|प्रतिशत|लाख|करोड़|टन|घंटे|घंटों|दिन|दिनों|per$|percent|lakh|crore|rupees|hours?|days?|tonnes?|kg|%)"


# ---------------------------------------------------------------- the pages
def model(online=False) -> Patram:
    c = Cache(HOME / "cache.jsonl")
    for f in (ROOT / "track2/data/cache.jsonl", ROOT / "track2/transport/cache.jsonl", ROOT / "suite/archive_cases/cache.jsonl", ROOT / "suite/samples/archive/answers.jsonl"):
        c.rows = {**(Cache(f).rows if f.exists() else {}), **c.rows}
    return Patram(c, online=online)


def corpora() -> dict[str, list[tuple[str, str, str | None]]]:
    """name -> (page, what Patram read, the printed original if we know it)"""
    m = model()

    def read(p: Path) -> str | None:
        try:
            return reading.read_page("md+el", str(p), m, m.cache, False)
        except NotCached:
            return None

    truth = json.loads((ROOT / "track2/data/truth.json").read_text(encoding="utf-8"))
    ours = json.loads((HOME / "truth.json").read_text(encoding="utf-8"))
    groups = {"English: 29 circulars and fee tables we wrote": [(ROOT / "track2/data/pages" / f"{p}.jpg", t) for p, t in truth.items()],
              "Hindi: 4 dense pages we wrote": [(HOME / f"{p}.jpg", t) for p, t in ours.items()],
              "Hindi: price memos we drew": [(ROOT / "suite/archive_cases" / s / "pages" / f, None) for s in ("dev", "test", "final") for c in map(json.loads, (ROOT / "suite/archive_cases" / s / "cases.jsonl").read_text(encoding="utf-8").splitlines()) if c["what"].startswith("hindi") for f in c["papers"][-1]["pages"]],
              "Hindi and English: official circulars (only on our computer)": [(p, None) for p in sorted((ROOT / "track2/transport/pages").glob("*.jpg"))]}
    out = {}
    for name, pages in groups.items():
        got = [(p.stem, t, true) for p, true in pages if (t := read(p))]
        if got:
            out[name] = got
    return out


# ---------------------------------------------------------------- the checks; none of them asks suite/chunks.py
def letters(t: str) -> str:
    return "".join(ch for ch in unicodedata.normalize("NFC", t) if unicodedata.category(ch)[0] in "LMN")


def broken(text: str, a: int, b: int) -> list[str]:
    """What is wrong at the two ends of text[a:b]?"""
    out = []
    for i in (a, b):
        if 0 < i < len(text) and not text[i - 1].isspace() and not text[i].isspace():
            out.append(f"word cut: {text[max(0, i - 12):i]}|{text[i:i + 12]}")
            continue
        before, after = text[:i].split()[-1:], text[i:].split()[:1]
        if i in (0, len(text)) or not before or not after or "\n" in text[max(0, i - 1):i + 1]:
            continue
        x, y = before[0], after[0]
        if re.search(r"(?i)^(rs\.?|₹|inr|रु\.?)$", x) and y[0].isdigit() or re.search(r"\d$", x) and (re.match(f"(?i){MONTH}", y) or re.match(UNIT, y) or y == "प्रति") or re.match("(per|प्रति)$", x) and re.search(r"\d|रुपये$", " ".join(text[:i].split()[-3:-1])):
            out.append(f"amount or date cut: {x}|{y}")
    return out


def by_letters(text: str, size: int = 600) -> list[tuple[int, int]]:
    return [(a, min(len(text), a + size)) for a in range(0, len(text), size)]


def near(words: list[str], page: str) -> bool:
    return letters("".join(words)) in page


def hard(pages, size: int = 120) -> tuple[int, int, int, int, int]:
    """The same pages in very short chunks, so that there are many more cuts. -> chunks, not the page's letters, badly cut, cuts, cuts that stand in the printed original"""
    n = other = bad = cuts = stand = 0
    for pid, read, true in pages:
        text, cs = chunks.cut(read, size, 40)
        page = letters(true or "")
        n, other = n + len(cs), other + sum(c.text != text[c.start:c.end] for c in cs)
        for c in cs:
            if w := broken(text, c.start, c.end):
                bad += 1
                print("    short chunks:", pid, w)
        for e in {c.end for c in cs if c.end < len(text) and text[c.end] != "\n"}:
            cuts += 1
            ok = near(text[:e].split()[-3:] + text[e:].split()[:3], page)
            stand += ok
            if true and not ok:
                print("    reads otherwise than printed:", pid, " ".join(text[:e].split()[-3:]), "|", " ".join(text[e:].split()[:3]))
    return n, other, bad, cuts, stand


def main() -> None:
    rng, wrong = random.Random(3), 0
    for name, pages in corpora().items():
        n = same = bad = lost = cuts = plain_cuts = plain_bad = printed = stand = differs = 0
        db = sqlite3.connect(":memory:")
        db.row_factory = sqlite3.Row
        db.execute("CREATE TABLE documents (id INTEGER PRIMARY KEY, name TEXT, state TEXT)")
        quickfind.prepare(db)
        rows = lambda sql, args=(): [dict(r) for r in db.execute(sql, args)]  # noqa: B023,E731
        texts, shown = {}, []
        for i, (pid, read, true) in enumerate(pages, 1):
            text, cs = chunks.cut(read)
            texts[i] = text
            differs += letters(text) != letters(html.unescape(re.sub(r"(?is)<(style|script|head)\b.*?</\1>|<[^>]*>", " ", read)))
            covered = [False] * len(text)
            for c in cs:
                n += 1
                same += c.text == text[c.start:c.end]
                if w := broken(text, c.start, c.end):
                    bad += 1
                    print("   ", pid, w)
                covered[c.start:c.end] = [True] * (c.end - c.start)
            heads = " ".join(c.head for c in cs)
            for part in re.findall(r"0+", "".join("1" if x else " " if text[k].isspace() else "0" for k, x in enumerate(covered))) and [text[m.start():m.end()] for m in re.finditer(r"0[0 ]*", "".join("1" if x else " " if text[k].isspace() else "0" for k, x in enumerate(covered)))]:
                for ln in filter(None, map(str.strip, part.split("\n"))):
                    if ln not in heads:  # headings and table heads stand beside their chunk
                        lost += 1
                        print("    lost:", pid, ln[:80])
            inner = {c.end for c in cs if c.end < len(text) and text[c.end] != "\n"}
            cuts += len(inner)
            for a, b in by_letters(text):
                if b < len(text):
                    plain_cuts += 1
                    plain_bad += bool(broken(text, b, b)[:1])
            if true:
                page = letters(true)
                for e in inner:
                    printed += 1
                    ok = near(text[:e].split()[-3:] + text[e:].split()[:3], page)
                    stand += ok
                    if not ok:
                        print("    reads otherwise than printed:", pid, " ".join(text[:e].split()[-3:]), "|", " ".join(text[e:].split()[:3]))
            db.execute("INSERT INTO documents VALUES (?,?,'ready')", (i, f"x/{pid}"))
            quickfind.put(db.execute, rows, i, quickfind.of_page(1, "text", read))
        for i, text in texts.items():
            ws = [w for w in dict.fromkeys(re.findall(r"[^\s|,.;:()।]{4,}", text))]
            for q in rng.sample(ws, min(4, len(ws))):
                for h in quickfind.find(rows, q, limit=5)["hits"]:
                    s = re.sub("[\u0001\u0002]", "", h["text"])
                    s = s.removeprefix("… ").removesuffix(" …")
                    t, at = texts[h["doc"]], -1
                    fits = False
                    while (at := t.find(s, at + 1)) >= 0:
                        fits = fits or not broken(t, at, at + len(s))
                    shown.append(fits)
                    if not fits:
                        print("    shown:", q, "->", s[:120])
        hn, ho, hb, hc, hs = hard(pages)
        wrong += ho + hb + (n - same) + bad + lost + differs + shown.count(False)
        print(f"{name}: {len(pages)} pages, {n} chunks\n  A  same letters as the page {same} of {n}; begins or ends inside a word, number, amount or date: {bad}; lines lost: {lost}; pages whose text differs from the reading: {differs}"
              f"\n     cuts inside running text: {cuts}. Cut after every 600 letters instead: {plain_bad} of {plain_cuts} cuts would be wrong"
              f"\n  B  lines shown by the search that are the page's own text: {sum(shown)} of {len(shown)}" + (f"\n  C  cuts whose six words stand side by side in the printed original: {stand} of {printed}" if printed else "")
              + f"\n  D  the same pages in chunks of 120 letters: {hn} chunks, not the page's letters {ho}, badly cut {hb}, cuts inside running text {hc}" + (f", of which {hs} stand side by side in the printed original" if pages[0][2] else ""))
    print("nothing wrong" if not wrong else f"{wrong} things are wrong")


def draw() -> None:
    from suite.make_archive import page

    HOME.mkdir(exist_ok=True)
    for k, blocks in enumerate(HINDI, 1):
        page(blocks).save(HOME / f"hindi_{k}.jpg", quality=90)
    (HOME / "truth.json").write_text(json.dumps({f"hindi_{k}": "\n".join(x for _, x in b) for k, b in enumerate(HINDI, 1)}, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")


def let_read() -> None:
    m = model(online=True)
    for p in sorted(HOME.glob("*.jpg")):
        print(p.name, len(reading.read_page("md+el", str(p), m, m.cache, True)), "letters")


if __name__ == "__main__":
    if "--draw" in sys.argv:
        draw()
    elif "--read" in sys.argv:
        let_read()
    else:
        main()
