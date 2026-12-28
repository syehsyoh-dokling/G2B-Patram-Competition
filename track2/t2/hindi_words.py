"""What code knows about a question in Hindi before Patram translates it: the day, the month, the hour, numbers with a unit, whether a price is asked for, and the meaning of everyday
words of an office. Patram alone turned Sunday into Saturday, "in the evening" into "on Saturday" and "what does it cost" into "how many" (sets 2 to 5).
"""
from __future__ import annotations

import re
import unicodedata

DAY = {"सोमवार": "Monday", "मंगलवार": "Tuesday", "बुधवार": "Wednesday", "गुरुवार": "Thursday", "बृहस्पतिवार": "Thursday", "शुक्रवार": "Friday", "शनिवार": "Saturday", "रविवार": "Sunday", "इतवार": "Sunday"}
MONTH = {"जनवरी": "January", "फरवरी": "February", "मार्च": "March", "अप्रैल": "April", "मई": "May", "जून": "June", "जुलाई": "July", "अगस्त": "August", "सितंबर": "September", "अक्टूबर": "October",
         "नवंबर": "November", "दिसंबर": "December"}
UNIT = {"साल": "years", "वर्ष": "years", "वर्षीय": "years", "किलो": "kg", "किलोग्राम": "kg", "हेक्टेयर": "hectares", "एकड़": "acres", "किलोमीटर": "km", "किमी": "km", "लीटर": "litres", "दिन": "days",
        "घंटे": "hours", "घंटा": "hours", "महीने": "months", "महीना": "months", "रात": "nights", "लोग": "persons", "लोगों": "persons", "मिनट": "minutes", "मिमी": "mm"}
NUMBER = {w: i for i, w in enumerate("शून्य एक दो तीन चार पाँच छह सात आठ नौ दस ग्यारह बारह".split())} | {"पांच": 5, "छः": 6, "पंद्रह": 15, "बीस": 20, "पच्चीस": 25, "तीस": 30, "चालीस": 40, "पचास": 50, "साठ": 60, "सत्तर": 70, "अस्सी": 80}
# everyday words of offices, markets, farms and hospitals; written as a general list, not from the questions of one set
WORDS = """विधवा=widow; विकलांग=person with a disability; दिव्यांग=person with a disability; बुजुर्ग=old person; वरिष्ठ नागरिक=senior citizen; मज़दूर=worker; किसान=farmer; छात्र=student; छात्रा=girl student;
विद्यार्थी=student; सैनिक=soldier; कर्मचारी=employee, staff; अधिकारी=officer; शिक्षक=teacher; गर्भवती=pregnant; महिला=woman; बच्चा=child; बच्चे=child; परिवार=family; पंजीकृत=registered; सदस्य=member;
सदस्यता=membership; पुस्तकालय=library; अस्पताल=hospital; चिड़ियाघर=zoo; उद्यान=garden, park; पौधशाला=nursery for plants; अतिथि गृह=guest house; विश्राम गृह=rest house; धर्मशाला=rest house; मंडी=market yard;
बाज़ार=market; प्रयोगशाला=laboratory; डाकघर=post office; थाना=police station; पंचायत=village council; नगर=town; स्टेशन=station; नाव=boat, ferry; नदी=river; नहर=canal; पुल=bridge; सड़क=road; गाड़ी=vehicle;
ट्रक=truck; साइकिल=bicycle; बैलगाड़ी=bullock cart; पौधा=plant, sapling; पौधे=plants, saplings; पेड़=tree; बीज=seed; घास=grass; फूल=flower; आम=mango; केला=banana; केले=banana; नारियल=coconut; नीम=neem; गुलाब=rose;
आलू=potato; प्याज़=onion; टमाटर=tomato; गेहूँ=wheat; चावल=rice; धान=paddy; खाद=manure, compost, fertiliser; उर्वरक=fertiliser; मिट्टी=soil; पानी=water; दूध=milk; अंडा=egg; अंडे=eggs; मछली=fish; गाय=cow; भैंस=buffalo;
बकरी=goat; भेड़=sheep; मुर्गी=hen; घोड़ा=horse; घोड़े=horse; ऊँट=camel; बैल=ox; कुत्ता=dog; कुत्ते=dog; जाँच=test; टीका=vaccination; टीके=vaccination; इलाज=treatment; दवा=medicine; सिलाई=sewing, tailoring; बुनाई=weaving;
कढ़ाई=embroidery; प्रशिक्षण=training; आवेदन=application; अंतिम तारीख=last date; पहचान पत्र=identity card; प्रमाण पत्र=certificate; रसीद=receipt; पर्ची=slip; चाबी=key; ताला=lock; जुर्माना=fine; छूट=discount;
जमानत=deposit; किराया=rent, fare, hire; शुल्क=charge, fee; कीमत=price; दाम=price; मरम्मत=repair; सफ़ाई=cleaning; कचरा=waste; शिकायत=complaint; बिजली=electricity; कमरा=room; कमरे=room; बिस्तर=bed; खाना=food, meal;
थाली=plate of food, meal; नाश्ता=breakfast; चाय=tea; कपड़े=clothes; कंबल=blanket; कुर्सी=chair; मेज़=table; तंबू=tent; शादी=wedding; अंतिम संस्कार=funeral; खोने=losing; खो=lose; देर=late; मुफ़्त=free of charge;
बंद=closed; खुलता=opens; खुला=open; शाम=evening; सुबह=morning; दोपहर=afternoon; रात=night; आधे=half; आधा=half; दूसरे=second; तीसरे=third; पहली=first; पहला=first; एक तरफ़=one way; वापसी=return"""
MEANING = dict(x.strip().split("=") for x in WORDS.replace("\n", " ").split(";"))
PERSON = {"विधवा": "widow", "विकलांग": "person with a disability", "दिव्यांग": "person with a disability", "वरिष्ठ नागरिक": "senior citizen", "मज़दूर": "worker", "किसान": "farmer", "छात्र": "student",
          "विद्यार्थी": "student", "सैनिक": "soldier", "कर्मचारी": "employee", "अधिकारी": "officer", "शिक्षक": "teacher", "गर्भवती": "pregnant woman", "पंजीकृत": "registered", "सदस्य": "member"}  # a rule may be for them
PRICE = re.compile(r"कितने (?:का|की|के|में)(?= |\?|$)|कितने (?:रुपये|रुपए|पैसे)|क्या (?:दाम|कीमत)|(?:फीस|शुल्क|किराया|कीमत|दाम|जुर्माना) (?:कितना|कितनी|कितने|क्या)")
HOUR = re.compile(r"(?:कितने|कब|किस) बजे")
_WORD = r"[\u0900-\u0963\u0970-\u097f]+"
CLOCK = re.compile(r"(\d{1,2}(?:[.:]\d\d)?|" + "|".join(NUMBER) + r") बजे")


def plain(t: str) -> str:
    """Hindi can write the same letter in two ways, with the dot inside or after it, and careless writers leave the dot out."""
    return unicodedata.normalize("NFD", t).replace("\u093c", "").replace("ँ", "ं")


_NUM = {plain(k): v for k, v in NUMBER.items()}


def hour(hindi: str) -> str | None:
    """'रात 1 बजे' -> '1 am', 'शाम 6 बजे' -> '6 pm'. None if no part of the day is named, or if the question asks for the hour."""
    t = plain(hindi)
    m = re.search(r"(\d{1,2}(?:[.:]\d\d)?|" + "|".join(sorted(_NUM, key=len, reverse=True)) + r") बजे", t)
    part = re.search("|".join(map(plain, ("रात", "शाम", "सुबह", "दोपहर"))), t)
    if not m or not part:
        return None
    n = m[1] if m[1][0].isdigit() else str(_NUM[m[1]])
    h = int(re.match(r"\d+", n)[0])
    if part[0] == plain("सुबह") or part[0] == plain("रात") and (h <= 5 or h == 12):
        return f"{n} am" if h != 12 else "midnight"
    return f"{n} pm" if not (part[0] == plain("दोपहर") and h == 11) else f"{n} am"


def names(table: dict[str, str], hindi: str) -> list[str]:
    t = f" {' '.join(re.findall(_WORD, plain(hindi)))} "
    return list(dict.fromkeys(e for h, e in table.items() if f" {plain(h)} " in t))


def quantities(hindi: str) -> list[str]:
    units = {plain(k): v for k, v in UNIT.items()}
    return [f"{a if a[0].isdigit() else _NUM[a]} {units[b]}" for a, b in re.findall(rf"(\d[\d,.]*|{_WORD}) ({_WORD})", re.sub(r"\s+", " ", plain(hindi)))
            if b in units and (a[0].isdigit() or a in _NUM and a != plain("एक"))]


def facts(hindi: str) -> list[str]:
    out = names(DAY, hindi) + names(MONTH, hindi) + quantities(hindi)
    return out + ([f"at {h}"] if (h := hour(hindi)) else [])


ASK = """These documents are in the archive:
{v}

A citizen asks in Hindi: "{q}"
{known}
Translate the question into English, word for word and complete. Keep every number, hour, day, month and person. Where a Hindi word means something that is named above, use the word from above. {price}Write only the English question."""


def prompt(hindi: str, vocabulary: str) -> str:
    t = f" {' '.join(re.findall(_WORD, plain(hindi)))} "
    known = [f"{h} = {e}" for h, e in MEANING.items() if f" {plain(h)} " in t]
    f = facts(hindi)
    lines = ([f"Some of its words: {'; '.join(known)}."] if known else []) + ([f"It names: {', '.join(f)}."] if f else [])
    return ASK.format(v=vocabulary, q=hindi, known="\n".join(lines), price='It asks for an amount of money: begin with "What is the price" or "How much must be paid". ' if PRICE.search(hindi) else
                      'It asks for the hour: begin with "At what time". ' if HOUR.search(hindi) else "")


_EN_DAY = r"(?:Mon|Tues|Wednes|Thurs|Fri|Satur|Sun)day"
_EN_CLOCK = r"(?:at )?\b\d{1,2}(?:[.:]\d\d)? ?(?:a\.?m\b\.?|p\.?m\b\.?|o'?clock(?: (?:in the|at) \w+)?|in the (?:morning|afternoon|evening)|at night)"


def corrected(hindi: str, en: str) -> str:
    """The English question with the day, the month, the hour and the numbers as the Hindi question says them."""
    en = re.sub(r"\s+", " ", en.strip().strip('"'))
    day, month = names(DAY, hindi), names(MONTH, hindi)
    have = re.findall(rf"\b{_EN_DAY}\b", en)
    if have and not day:
        en = re.sub(rf"\s*\b(?:on )?(?:a )?{_EN_DAY}s?\b", "", en)
    elif len(day) == 1 and day[0] not in have:
        en = en.replace(have[0], day[0]) if len(have) == 1 else f"{en} (on {day[0]})"
    found = re.findall(rf"\b({'|'.join(MONTH.values())})\b", en)
    if len(month) == 1 and month[0] not in found:
        en = en.replace(found[0], month[0]) if len(found) == 1 else f"{en} (in {month[0]})"
    lost = [e for e in names(PERSON, hindi) if not any(re.search(rf"\b{w}", en, re.I) for w in [e.split()[-1 if e.startswith("person") else 0][:6]])]
    if lost:
        en = f"{en.rstrip(' ?')} (for: {', '.join(lost)})?"
    if h := hour(hindi):
        en = f"{re.sub(_EN_CLOCK, '', en, flags=re.I).strip(' ?')} at {h}?"
        en = re.sub(r"\s+", " ", en)
    said = re.findall(r"\d[\d,.]*", en)
    add = [x for x in quantities(hindi) if x.split()[0].rstrip(".,") not in [s.rstrip(".,") for s in said] and not re.search(rf"\b{_SPELLED.get(x.split()[0], '#')}\b", en, re.I)]
    return f"{en} ({', '.join(add)})" if add else en


_SPELLED = {str(i): w for i, w in enumerate("zero one two three four five six seven eight nine ten eleven twelve".split())}
