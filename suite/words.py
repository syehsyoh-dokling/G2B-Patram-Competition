"""Questions in Gujarati, Bengali, Tamil, Telugu and Kannada, asked in English from here on. Patram translates; a small word list and the names in the archive help it.

Patram alone took "মোট পরিমাণ" of a bill for a quantity and wrote "Korea's Sea Goods" for Sagar Goods Carriers. So the words of bills that stand in the question are given
to it with their meaning, and the companies of the archive with their right spelling. Numbers and codes are copied by the program.
"""
from __future__ import annotations

import re
import unicodedata

LETTERS = re.compile("[\u0980-\u0dff]")
# meaning -> the beginnings of the words in Gujarati, Bengali, Tamil, Telugu, Kannada
WORDS = {
    "total amount": ("કુલ રકમ", "মোট পরিমাণ", "মোট টাকা", "মোট অঙ্ক", "மொத்தத் தொகை", "மொத்த தொகை", "మొత్తం", "ಒಟ್ಟು ಮೊತ್ತ"),
    "tax": ("કર ", "ટેક્સ", "কর ", "ট্যাক্স", "வரி", "పన్ను", "ತೆರಿಗೆ"),
    "packages": ("પેકેજ", "નંગ", "প্যাকেজ", "প্যাকেট", "பொதி", "பெட்டி", "ప్యాకేజ", "పెట్టె", "ಪ್ಯಾಕೇಜ", "ಪೆಟ್ಟಿಗೆ"),
    "vehicle": ("વાહન", "ટ્રક", "গাড়ি", "ট্রাক", "যান", "வாகன", "லாரி", "వాహన", "లారీ", "ವಾಹನ", "ಲಾರಿ"),
    "goods": ("માલ", "মাল", "পণ্য", "பொருட்க", "சரக்கு", "సరుకు", "ಸರಕು"),
    "bill": ("બિલ", "বিল", "பில்", "బిల్", "ಬಿಲ್"),
    "payment, to pay": ("ચુકવણી", "ચૂકવ", "পরিশোধ", "পেমেন্ট", "செலுத்த", "చెల్లి", "ಪಾವತಿ"),
    "days": ("દિવસ", "দিন", "நாட்க", "రోజు", "ದಿನ"),
    "hours": ("કલાક", "ঘণ্টা", "ঘন্টা", "மணிநேர", "மணி நேர", "గంట", "ಗಂಟೆ"),
    "e-way bill": ("ઈ-વે", "ই-ওয়ে", "இ-வே", "ఈ-వే", "ಇ-ವೇ"),
    "valid until": ("માન્ય", "বৈধ", "செல்லுபடி", "చెల్లుబాటు", "ಮಾನ್ಯ"),
    "date": ("તારીખ", "তারিখ", "தேதி", "తేదీ", "ದಿನಾಂಕ"),
    "supplier": ("સપ્લાયર", "সরবরাহকারী", "সাপ্লায়ার", "சப்ளையர்", "సరఫరాదారు", "ಪೂರೈಕೆದಾರ"),
    "transport charge, freight": ("ભાડું", "ভাড়া", "ভাড়া", "వాహన ఛార్జీ", "రవాణా", "ಸಾಗಣೆ"),
    "rent": ("வாடகை", "అద్దె", "ಬಾಡಿಗೆ"),
    "price": ("કિંમત", "ভাব", "দাম", "விலை", "ధర", "ಬೆಲೆ"),
    "damaged": ("નુકસાન", "ক্ষতি", "சேதம", "பாதிப்ப", "దెబ్బతిన్న", "ಹಾನಿ"),
    "warehouse": ("ગોડાઉન", "গুদাম", "கிடங்க", "గిడ్డంగి", "ಗೋದಾಮು"),
    "gate": ("ગેટ", "গেট", "கேட்", "గేట్", "ಗೇಟ್"),
    "waiting time of the truck": ("રાહ જો", "দাঁড়া", "காத்திரு", "నిరీక్ష", "ಕಾಯ"),
    "cement": ("સિમેન્ટ", "সিমেন্ট", "சிமெண்ட்", "సిమెంట్", "ಸಿಮೆಂಟ್"),
    "telephone number": ("ફોન", "ফোন", "தொலைபேசி", "ఫోన్", "ಫೋನ್"),
}
ASK = ("Translate this question to English. It is about supplier bills, transport papers and agreements. Translate only what is there; do not add anything. Copy numbers and codes as they are.\n"
       "{help}Question: {question}\nWrite only the English question.")


def meanings(question: str) -> dict[str, str]:
    """The words of the list that stand in the question -> what they mean here."""
    return {w: m for m, words in WORDS.items() for w in words if re.search(r"(?<![ঀ-෿])" + re.escape(w), question)}


def prompt(question: str, names=()) -> str:
    known = "; ".join(f"{w.strip()} = {m}" for w, m in meanings(question).items())
    return ASK.format(question=question, help=(f"Words: {known}.\n" if known else "") + (f"If a company is named, it is one of these: {', '.join(names)}.\n" if names else ""))


def numbers(question: str, english: str) -> str:
    """A number must not get lost on the way."""
    return english + "".join(f" ({n})" for n in re.findall(r"[A-Z0-9][A-Z0-9/-]{4,}", question) if n not in english)


def english(ask, question: str, names=()) -> str:
    """ask(prompt, max_tokens) -> text. A question in other letters comes back as it is."""
    if not LETTERS.search(question):
        return question
    return numbers(question, " ".join((ask(prompt(question, list(names)[:12]), 160) or "").split()) or question)


# ---------- one value of one bill: no search is needed, the gate has checked it already ----------
CODE = re.compile(r"\b(?=[A-Z0-9/-]*\d)[A-Z0-9]+(?:[/-][A-Z0-9]+)+\b|\b[A-Z]{2,}\d{3,}\b")
VALUE = {"total amount": "grand_total", "packages": "packages", "vehicle": "vehicle_number", "valid until": "valid_until"}
OF = r"(?:of|on|for|in) (?:the )?(?:tax )?(?:invoice|bill) N"
ENGLISH = {"grand_total": rf"what (?:is|was) the (?:grand )?total(?: amount)?(?: with tax)? {OF}", "packages": rf"how many packages (?:are|were)(?: there)? {OF}",
           "vehicle_number": rf"(?:which|what) (?:vehicle|truck|lorry) (?:brought|carried) the goods {OF}", "valid_until": rf"until when (?:is|was) the e-?way bill {OF} valid"}

BILL = r"(?:बिल|चालान|इनवॉइस) N"
HINDI = {"grand_total": rf"{BILL} (?:की|का) कुल (?:राशि|रकम) (?:कितनी|कितना|क्या) है", "packages": rf"{BILL} में कितने (?:पैकेज|नग) हैं",
         "vehicle_number": rf"{BILL} का माल (?:किस|कौन सी) (?:गाड़ी|ट्रक|वाहन) (?:से|में) आया", "valid_until": rf"{BILL} का ई-वे बिल (?:किस तारीख तक|कब तक) (?:मान्य|वैध) है"}
same = lambda s: unicodedata.normalize("NFC", s)  # noqa: E731  (some Hindi letters can be typed in two ways)


def one_value(question: str) -> tuple[str, str] | None:
    """(number of the bill, name of the value) if the question asks for one checked value of one bill and for nothing else; None sends it to the search."""
    codes = set(CODE.findall(question))
    if len(codes) != 1:
        return None
    code = codes.pop()
    if LETTERS.search(question):
        asked = set(meanings(question).values()) - {"bill", "goods", "e-way bill"}
        return (code, VALUE[next(iter(asked))]) if len(asked) == 1 and asked <= set(VALUE) else None
    plain = " ".join(question.replace(code, " N ").split()).rstrip(" ?").lower().replace(" n", " N")
    return next(((code, k) for forms in (ENGLISH, HINDI) for k, form in forms.items() if re.fullmatch(same(form), same(plain.rstrip(" ।")))), None)
