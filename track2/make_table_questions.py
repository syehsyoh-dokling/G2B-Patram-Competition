"""Questions that need a calculation over a table or a chart. Written, with their answers, before any model saw them.

The answers are worked out here from the content of the corpus (corpus/content.py), not from what a model read.
dev: documents V01-V07, used to write the prompts. test and final: documents T01-T22, run after the code was frozen.

  python track2/make_table_questions.py     # writes data/table_questions.json
"""
from __future__ import annotations

import json
from pathlib import Path

OUT = Path(__file__).resolve().parent / "data" / "table_questions.json"
Q: list[dict] = []


def q(split, question, gold, pages, lang="en"):
    """gold: a number, a list of accepted spellings, or None (the library does not hold it)"""
    if gold is None:
        must = []
    elif isinstance(gold, list):
        must = [gold]
    else:
        g = round(gold, 2)
        must = [list(dict.fromkeys([f"{g:.2f}".rstrip("0").rstrip("."), f"{g:.1f}".rstrip("0").rstrip("."), *([f"{g:.0f}"] if abs(g - round(g)) < 0.005 else [])]))]
    Q.append(dict(id=f"tab{split}{sum(x['split'] == split for x in Q) + 1:02d}", split=split, type="table" if must else "none", lang=lang, question=question, must=must,
                  pages=pages.split() if pages else [], family=pages.split()[0].rsplit("-", 1)[0] if pages else ""))


D = "dev"
q(D, "How much more does a single room cost per year than a dormitory place in seat rent, under the hostel circular now in force?", 7800 - 2650, "V02-2")
q(D, "What does a student in a double room pay altogether per year at present, with seat rent, electricity and water, and the security deposit?", 5250 + 1600 + 2500, "V02-2")
q(D, "Which skill course has the most seats?", ["Two-wheeler repair"], "V06-1")
q(D, "How many seats are there in all skill courses together?", 40 + 35 + 25 + 30, "V06-1")
q(D, "What is the average fee of the short skill courses?", (900 + 750 + 1200 + 1050) / 4, "V06-1")
q(D, "How many bus passes did all depots issue together in 2025-26?", 3420 + 1860 + 2275 + 2940, "V04-1")
q(D, "By how much did the district share of bus fares rise from 2024-25 to 2025-26?", 72.9 - 61.4, "V04-3")
q(D, "What percentage of all failed water samples came from the South zone?", 100 * 41 / (18 + 41 + 27 + 12 + 33), "V07-1")
q(D, "In how many zones did more than 20 water samples fail?", 3, "V07-1")
q(D, "How much higher was the residual chlorine in January than in July?", 0.42 - 0.22, "V07-2")
q(D, "For which group of seeds is the support percentage the lowest?", ["Long duration"], "V05-2")
q(D, "How many more applications for bus passes came in July than in April?", 2600 - 400, "V04-2")
q(D, "By how much did the seat rent of a dormitory place go up from the old hostel circular to the new one?", 2650 - 2400, "V01-2 V02-2")
q(D, "सभी कौशल कोर्स में कुल कितनी सीटें हैं?", 130, "V06-1", "hi")
q(D, "What was the average age of the students on the skill courses?", None, "")
q(D, "How much more did the printing of bus passes cost in 2023-24 than in 2022-23?", None, "")

T = "test"
q(T, "How much more book grant per year does a Group I student get than a Group IV student at present?", 3100 - 1050, "T03-2")
q(T, "By how much did the monthly maintenance of a Group I hosteller rise from Circular SCH/14/2024 to Circular SCH/09/2025?", 1150 - 1000, "T01-2 T02-2")
q(T, "How much higher is a hosteller's monthly maintenance than a day scholar's in Group III under the scholarship now in force?", 610 - 385, "T03-2")
q(T, "Which certificate takes the longest at present, going by its time limit?", ["Legal heir"], "T05-1")
q(T, "How much do a residence certificate and an income certificate cost together now?", 45 + 45, "T05-1")
q(T, "By how much was the fee for a solvency certificate raised in the revised order?", 320 - 250, "T04-1 T05-1")
q(T, "How many kinds of certificate cost more than Rs 50 now?", 3, "T05-1")
q(T, "What is the difference between the weekday rent and the weekend rent of Ashoka Hall?", 12500 - 9000, "T06-2")
q(T, "How many people can the three community halls hold together?", 450 + 250 + 120, "T06-2")
q(T, "What must be paid in all for Banyan Hall on a weekday, rent and deposit together?", 2800 + 1500, "T06-2")
q(T, "How much more per kilolitre does a factory pay than a home for monthly water use up to 10 kilolitres, at present?", 35.00 - 7.25, "T09-1")
q(T, "What does a new 20 mm water connection cost in total now, connection fee and road repair together?", 2450 + 850, "T09-2")
q(T, "By how much did the connection fee for a 25 mm pipe go up with the new water charges?", 3800 - 3300, "T08-2 T09-2")
q(T, "How much more relief is paid per hectare for an orchard than for a rain-fed crop?", 22500 - 8500, "T10-2")
q(T, "Which animal brings the lowest relief when it is lost?", ["Goat or sheep", "goat", "sheep"], "T10-2")
q(T, "How many vending places are there in all four places together?", 85 + 60 + 110 + 45, "T11-2")
q(T, "Where is the monthly charge for a moving cart the highest?", ["Clock Tower"], "T11-2")
q(T, "How much cheaper is a moving cart than a fixed stall on Bus stand road?", 590 - 210, "T11-2")
q(T, "How many thousand applications came in for income and residence together in 2025-26?", 41.2 + 33.6, "T12-2")
q(T, "What percentage of all complaints at the counters was about delay?", 100 * 310 / 880, "T12-4")
q(T, "How many complaints did the service counters receive in total?", 310 + 180 + 60 + 90 + 240, "T12-4")
q(T, "How many days faster were the town counters than the village counters in the first quarter?", 12.6 - 8.4, "T12-3")
q(T, "By how much did the fees collected at the counters grow from 2023-24 to 2025-26?", 58.7 - 38.6, "T12-5")
q(T, "What did the counters spend on salaries over the three years together?", 212.4 + 229.8 + 251.3, "T12-5")
q(T, "In how many quarters did the village counters need more than 10 days on average?", 3, "T12-3")
q(T, "How many marks do all papers of the clerk recruitment test carry together?", 100 + 75 + 50 + 50 + 25, "T13-2")
q(T, "How many minutes longer is the general knowledge paper than the English paper?", 90 - 60, "T13-2")
q(T, "How much more does a non-resident pay than a resident for a cast net licence?", 800 - 350, "T14-1")
q(T, "Which kind of fishing gear has the smallest daily limit?", ["Rod and line"], "T14-1")
q(T, "How much more district support does a 3 kW solar plant get than a 1 kW plant?", 30000 - 12000, "T15-2")
q(T, "How large is the difference in the hotel limit between the capital city and other places for level 9 and above?", 3200 - 2300, "T16-2")
q(T, "Which pay level gets the lowest daily allowance in the capital city?", ["Level 1 to 4"], "T16-2")
q(T, "How much do a house above 50 square metres and a shop pay together in a month for waste collection?", 60 + 140, "T18-2")
q(T, "How many boys trained at the coaching centres in all sports together in 2025-26?", 220 + 160 + 185 + 140 + 45, "T20-1")
q(T, "What was the total number of girls trained in 2025-26?", 95 + 130 + 170 + 110 + 60, "T20-1")
q(T, "How many more boys than girls trained in football?", 220 - 95, "T20-1")
q(T, "How many state medals were won in all the years shown together?", 6 + 11 + 9 + 17 + 22 + 28, "T20-2")
q(T, "What was the average number of state medals per year?", (6 + 11 + 9 + 17 + 22 + 28) / 6, "T20-2")
q(T, "How many pieces of furniture are to be supplied to the reading rooms in all?", 104 + 624 + 130 + 26, "T21-2")
q(T, "How many times as many chairs as reading tables are to be supplied?", 624 / 104, "T21-2")
q(T, "How many times as high is the repair charge for concrete as for gravel?", 4150 / 480, "T22-2")
q(T, "Which road surface is the cheapest to repair?", ["Gravel"], "T22-2")
q(T, "चारों स्थानों पर मिलाकर ठेले वालों के लिए कुल कितने स्थान हैं?", 300, "T11-2", "hi")
q(T, "काउंटरों पर कुल कितनी शिकायतें आईं?", 880, "T12-4", "hi")
q(T, "कंक्रीट और बजरी की सड़क के मरम्मत शुल्क में कितना अंतर है?", 4150 - 480, "T22-2", "hi")
q(T, "फ़ुटबॉल में लड़कों की संख्या लड़कियों से कितनी अधिक है?", 125, "T20-1", "hi")
q(T, "How much more did the counters spend on electricity than on drinking water?", None, "")
q(T, "What was the average height of the trainees in athletics?", None, "")
q(T, "How many state medals were won in total from 2010 to 2015?", None, "")
q(T, "By how much did the price of a railway ticket rise between 2024 and 2025?", None, "")
q(T, "How many more fish were caught in the reservoir in 2025 than in 2024?", None, "")

# Written after the first run on "test", when its mistakes had been seen and repaired, and before any run on these questions.
# Same documents, but other cells and other calculations.
F = "final"
q(F, "How many marks more does the general knowledge paper carry than the typing test?", 100 - 25, "T13-2")
q(F, "What is the average length of the English and the Hindi paper in minutes?", (60 + 60) / 2, "T13-2")
q(F, "How much more does a non-resident pay than a resident for a boat with net?", 4100 - 1750, "T14-1")
q(F, "How many kilograms a day may be caught with a gill net more than with a cast net?", 45 - 20, "T14-1")
q(F, "What do a rod and line licence and a cast net licence cost a resident together?", 120 + 350, "T14-1")
q(F, "How many more units a month does a 3 kW solar plant give than a 2 kW plant?", 330 - 220, "T15-2")
q(F, "How much lower is the daily allowance in other places than in the capital city for level 5 to 8?", 750 - 560, "T16-2")
q(F, "Which pay level has the highest hotel limit in the capital city?", ["Level 9"], "T16-2")
q(F, "How much more does a hotel pay each month for waste collection than a shop or office?", 750 - 140, "T18-2")
q(F, "How many girls trained in hockey and kabaddi together?", 130 + 110, "T20-1")
q(F, "In which sport did the fewest boys train?", ["Archery"], "T20-1")
q(F, "What percentage of all girls trained in athletics?", 100 * 170 / 565, "T20-1")
q(F, "By how many did the state medals grow from 2022-23 to 2024-25?", 22 - 9, "T20-2")
q(F, "In how many years were more than 10 state medals won?", 4, "T20-2")
q(F, "How many more book racks than notice boards are to be supplied?", 130 - 26, "T21-2")
q(F, "How much higher is the guarantee deposit per square metre for concrete than for asphalt?", 830 - 540, "T22-2")
q(F, "What are the repair charge and the guarantee deposit for paver blocks together, per square metre?", 1350 + 270, "T22-2")
q(F, "How much more relief is paid for a cow or buffalo than for a bullock?", 37500 - 32000, "T10-2")
q(F, "What is the total monthly charge for a moving cart and a fixed stall at Temple street?", 160 + 430, "T11-2")
q(F, "How many more complaints were about a wrong entry than about a fee dispute?", 180 - 90, "T12-4")
q(F, "By how much did the copy fee for a map sheet go up in the revised fee order?", 110 - 80, "T04-2 T05-2")
q(F, "How much more is the book grant of Group II than that of Group III under the scholarship now in force?", 2050 - 1400, "T03-2")
q(F, "हॉकी में लड़के लड़कियों से कितने ज़्यादा हैं?", 160 - 130, "T20-1", "hi")
q(F, "How many more girls than boys trained in swimming?", None, "")
q(F, "What is the total weight of the furniture for the reading rooms?", None, "")
q(F, "By how much did the number of fishing licences grow from 2024 to 2025?", None, "")

if __name__ == "__main__":
    OUT.write_text(json.dumps(Q, indent=1, ensure_ascii=False), encoding="utf-8", newline="\n")
    print(len(Q), "questions:", {s: sum(x["split"] == s for x in Q) for s in ("dev", "test", "final")})
