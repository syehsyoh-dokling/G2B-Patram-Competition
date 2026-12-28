"""New documents and questions for system M: a market yard with trucks, cold store, loading workers and shops. Everything is invented.

  python track2/fresh/make_fresh.py        # draws the pages (needs the Windows fonts and, for the Hindi pages, Edge)

Written on 25 December 2026, after the code of system M was finished and before any of these pages was read. FROZEN.txt holds the hashes.
"""
from __future__ import annotations

import json
import random
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parents[1]), str(HERE.parent / "corpus")]
import content  # noqa: E402
import make_corpus as mc  # noqa: E402
from content import bar, h, line, p, sign, stamp, table  # noqa: E402

OFFICE = "Market Committee Office, Devgiri"
DOCS: list[dict] = []


def doc(i, look, number, date, title, pages, family=None):
    DOCS.append(dict(id=i, look=look, number=number, date=date, title=title, pages=pages, family=family or i))


def weighbridge(first, hours, slip, rows):
    return [[h("1. Hours"), p(f"{first} The weighbridge at Gate 1 is open from {hours}, also on Sundays."),
             h("2. The slip"), p(f"Every truck gets a printed slip. It is valid for {slip} hours and is shown at the auction hall."),
             h("3. Second weighing"), p("A second weighing of the same truck on the same day is charged at half."),
             h("4. Complaints"), p("A trader who doubts the weight asks for a new weighing within 2 hours. If the first weight was wrong by more than 40 kg, the fee is returned."),
             sign("Secretary")],
            [h("5. Charges"), table([4, 3, 3], [["Vehicle", "Empty (Rs)", "Loaded (Rs)"], *rows], "Table 1: Charge for one weighing"), stamp("MARKET COMMITTEE")]]


doc("F01", "scan", "WB/02/2025", "10 April 2025", "Weighbridge: hours and charges",
    weighbridge("This order takes effect from the date of issue.", "6.00 am to 10.00 pm", 8, [["Pickup van", "40", "60"], ["Six-wheel truck", "70", "110"], ["Ten-wheel truck", "100", "160"], ["Trailer", "150", "240"]]))
doc("F02", "photo", "WB/05/2026", "8 April 2026", "Weighbridge: hours and charges (revised)",
    weighbridge("This order replaces order No. WB/02/2025.", "5.00 am to 11.00 pm", 12, [["Pickup van", "45", "70"], ["Six-wheel truck", "80", "125"], ["Ten-wheel truck", "115", "180"], ["Trailer", "170", "270"]]), "F01")
doc("F03", "clean", "CS/03/2026", "2 February 2026", "Cold store: booking and rent", [
    [h("Booking"), p("Space is booked at the desk of the cold store at least 3 days before the goods arrive. An advance of 20 per cent of the first month's rent is paid with the booking."),
     h("Short stay"), p("Rent is counted by the month. Goods that stay less than ten days are charged half of the monthly rent."),
     h("Condition of goods"), p("Goods must be dry, sorted and packed in plastic crates. Wet sacks are refused at the door.")],
    [h("Rent"), table([4, 3, 4], [["Goods", "Temperature", "Rent for one crate a month (Rs)"], ["Potato", "3 °C", "18"], ["Tomato", "12 °C", "26"], ["Mango", "13 °C", "34"], ["Leafy vegetables", "2 °C", "30"],
                                 ["Cut flowers", "4 °C", "42"]], "Table 1: Temperature and rent")],
    [h("Power failure"), p("The generator starts within 4 minutes. If goods are spoiled because the cooling stopped, the store pays up to 60 per cent of their market value."),
     h("Collecting the goods"), p("The owner collects the goods within 5 days after the end of the paid period. After that they are sold by auction."), sign("Manager, Cold Store")]])
doc("F04", "forward", "LAB/01/2026", "15 January 2026", "Loading workers: hours, pay and safety", [
    [h("Hours"), p("The day shift runs from 6.00 am to 2.00 pm with a rest of 30 minutes. Work between 10.00 pm and 5.00 am is paid 25 per cent more."),
     h("Weight"), p("No worker carries a bag of more than 50 kg alone."), h("Badge"), p("Only registered workers enter the yard. The badge costs Rs 80 and is valid for two years.")],
    [h("Pay for one bag"), table([5, 3], [["Work", "Pay for one bag (Rs)"], ["Unloading from a truck", "6.40"], ["Loading on a truck", "7.20"], ["Stacking in the godown", "4.80"], ["Weighing and stitching", "3.60"]], "Table 1: Rates by day")],
    [h("Accidents"), p("A worker who is hurt at work receives Rs 450 a day for up to 30 days. The accident is written in the register on the same day."),
     h("Equipment"), p("The committee gives gloves and a head pad free of charge. Gloves are replaced every 3 months."), stamp("LABOUR CELL")]])
doc("F05", "scan", "PRK/04/2025", "20 August 2025", "Truck parking and entry passes", [
    [h("1. Parking"), p("Trucks park only in the marked yard, with the engine switched off. A truck that brings goods to the market pays half of the parking charge."),
     h("2. Entry pass"), p("Regular visitors take a monthly entry pass. It is valid for 30 days. A lost pass is replaced for Rs 100."), h("3. Other rules"), p("Cooking and washing of trucks in the yard is not allowed.")],
    [h("4. Charges"), table([4, 3, 3, 3], [["Vehicle", ("Parking charge (Rs)", 1, 3)], ["", "Up to 6 hours", "6 to 24 hours", "Each further day"], ["Pickup van", "30", "60", "90"], ["Six-wheel truck", "60", "110", "160"],
                                           ["Ten-wheel truck", "90", "170", "240"], ["Trailer", "140", "260", "380"]], "Table 1: Parking")],
    [h("5. Trucks in the yard"), line("Trucks that entered the yard, 2024", ["Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"], {"Trucks": [42, 47, 39, 31, 35, 44, 58, 63, 52]}, "hundred trucks"),
     h("6. Rest room for drivers"), p("A bed costs Rs 70 a night. The bath is free of charge."), sign("Yard Supervisor")]])
doc("F06", "clean", "PRK/04/2025-C1", "12 March 2026", "Corrigendum to the order on truck parking and entry passes", [
    [p("In the order on truck parking and entry passes, No. PRK/04/2025 dated 20 August 2025, the following changes are made. All other rules stay as they are."),
     ("list", ["In rule 2, for the words 'valid for 30 days', read 'valid for 45 days'.", "In rule 2, for the price of a lost pass of 'Rs 100', read 'Rs 150'."]), stamp("CORRIGENDUM"), sign("Secretary")]], "F05")
doc("F07", "clean", "REP/2026", "30 May 2026", "Annual report of the market yard, 2025-26", [
    [h("The year in short"), p("In 2025-26 the market yard received 1,18,400 tonnes of goods, 7 per cent more than in the year before. 312 traders hold a licence, among them 41 women."),
     h("Work done"), p("The auction hall got a new roof and 26 fans. The road behind Gate 2 was repaired before the rains.")],
    [h("Arrivals"), bar("Arrivals by crop", ["Onion", "Potato", "Tomato", "Grapes", "Wheat"], {"2024-25": [38.2, 27.4, 19.6, 11.3, 14.2], "2025-26": [41.5, 29.8, 17.9, 13.7, 15.5]}, "thousand tonnes")],
    [h("Complaints"), bar("Complaints received in 2025-26, by cause", ["Late payment", "Wrong weight", "Rough handling", "Parking", "Dirty toilets"], {"Complaints": [96, 71, 54, 38, 63]}, "complaints"),
     p("88 per cent of the complaints were answered within 15 days.")],
    [h("Money"), table([5, 3], [["Income", "Rs lakh"], ["Market fee", "412.6"], ["Cold store rent", "84.9"], ["Parking", "57.3"], ["Weighbridge", "22.1"]], "Table 1: Income in 2025-26"),
     table([5, 3], [["Expense", "Rs lakh"], ["Salaries", "198.4"], ["Repairs", "121.7"], ["Electricity", "76.5"], ["Cleaning", "43.2"]], "Table 2: Expenses in 2025-26")]])
doc("F08", "photo", "SHP/07/2026", "21 July 2026", "Shops in the new market building: rent and auction", [
    [h("How shops are given"), p("The shops are given by auction. The form costs Rs 500, which is not returned. One person may hold at most two shops."),
     h("Rent"), p("Groups of women pay 10 per cent less rent. A deposit of three months' rent is paid before the keys are handed over."),
     h("Sub-letting"), p("A shop may not be let to another person. The fine is Rs 5,000 and the shop is taken back.")],
    [h("Blocks"), table([2, 3, 3, 3], [["Block", "Size (sq m)", "Monthly rent (Rs)", "Shops free"], ["A", "12", "2,400", "5"], ["B", "18", "3,500", "8"], ["C", "25", "4,800", "3"], ["D", "40", "7,000", "2"]], "Table 1: Shops by block")],
    [h("Dates"), table([5, 4], [["Step", "Date"], ["Forms are given out from", "3 August 2026"], ["Last day for forms", "28 August 2026"], ["Auction", "9 September 2026"], ["Keys are handed over", "1 October 2026"]], "Table 1: Calendar"),
     p("The first rent is paid within 7 days of the auction."), stamp("ESTATE CELL")]])
HINDI = {"F09": ("clean", [
    [("h", "बाज़ार समिति कार्यालय, देवगिरि"), ("p", "क्रमांक SAF/03/2026, दिनांक 14 मार्च 2026"), ("h", "मंडी की सफ़ाई और कचरा"), ("p", "गीला कचरा हर दिन सुबह 6 बजे उठाया जाता है। सूखा कचरा मंगलवार और शुक्रवार को उठाया जाता है। हर दुकानदार अपनी दुकान के सामने दो डिब्बे रखेगा, हरा डिब्बा गीले कचरे के लिए और नीला डिब्बा सूखे कचरे के लिए।"),
     ("p", "डिब्बे के बाहर कचरा फेंकने पर पहली बार 300 रुपये और दूसरी बार 800 रुपये का जुर्माना लगेगा। तीसरी बार दुकान का लाइसेंस सात दिन के लिए रोक दिया जाएगा।")],
    [("h", "सड़ा हुआ माल और शौचालय"), ("p", "सड़ा हुआ माल 12 घंटे के भीतर मंडी से हटाना होगा। समिति से हटवाने पर हर गाड़ी के 250 रुपये लगेंगे।"), ("p", "शौचालय दिन में चार बार साफ़ किए जाते हैं। शिकायत गेट 1 के कार्यालय में लिखवाई जा सकती है और उसका उत्तर दो दिन में दिया जाएगा।")]]),
    "F10": ("scan", [
    [("h", "बाज़ार समिति कार्यालय, देवगिरि"), ("p", "क्रमांक KVG/02/2026, दिनांक 5 फ़रवरी 2026"), ("h", "किसान विश्राम गृह और भोजनालय"), ("p", "मंडी में माल लाने वाले किसान विश्राम गृह में ठहर सकते हैं। एक बिस्तर का शुल्क 40 रुपये प्रति रात है। कोई किसान लगातार तीन रात से अधिक नहीं ठहर सकता।"),
     ("p", "ठहरने के लिए किसान पहचान पत्र और गेट की पर्ची दिखानी होगी। विश्राम गृह में 32 बिस्तर हैं, जिनमें से 8 बिस्तर महिलाओं के लिए अलग कमरे में हैं।")],
    [("h", "भोजनालय"), ("p", "भोजन की एक थाली 35 रुपये की है। छह साल से छोटे बच्चों का भोजन मुफ़्त है। दोपहर का भोजन 11:30 बजे से 2:30 बजे तक और रात का भोजन 7 बजे से 9:30 बजे तक मिलता है।"),
     ("p", "सामान रखने का लॉकर 10 रुपये प्रति दिन पर मिलता है। लॉकर की चाबी खोने पर 120 रुपये देने होंगे।")]])}

T, G = "text", "table"
Q = [  # language, type, question, groups of accepted answers, pages; written before any page was read
    ("en", "version", "Until what time at night is the weighbridge open now?", ["11.00|11 pm|11:00"], "F02-1"),
    ("en", "version", "What does it cost to weigh a loaded ten-wheel truck now?", ["180"], "F02-2"),
    ("en", "version", "What is the present charge for weighing an empty pickup van?", ["45"], "F02-2"),
    ("en", "multi", "What does a loaded six-wheel truck pay for its second weighing on the same day?", ["62.5"], "F02-1 F02-2"),
    ("en", T, "By how many kilograms must a weight be wrong before the fee is given back?", ["40"], "F02-1 F01-1"),
    ("en", G, "How much rent is paid per month for a crate of mangoes in the cold store?", ["34"], "F03-2"),
    ("en", "multi", "What is charged for a crate of tomatoes that stays six days in the cold store?", ["13"], "F03-1 F03-2"),
    ("en", T, "How fast does the generator of the cold store come on when the power fails?", ["4|four"], "F03-3"),
    ("en", "multi", "How many days ahead must space in the cold store be booked, and within how many days after the paid period must the goods be collected?", ["3|three", "5|five"], "F03-1 F03-3"),
    ("en", T, "What is the heaviest bag one loading worker may carry alone?", ["50"], "F04-1"),
    ("en", "multi", "What is a worker paid for unloading one bag from a truck at midnight?", ["8"], "F04-1 F04-2"),
    ("en", G, "How much does a worker earn for stacking a bag in the godown by day?", ["4.80"], "F04-2"),
    ("en", "multi", "What does a worker's badge cost, and how much does a worker who is hurt receive per day?", ["80", "450"], "F04-1 F04-3"),
    ("en", G, "What does a trailer without goods for the market pay for 10 hours of parking?", ["260"], "F05-2"),
    ("en", "multi", "What does a six-wheel truck that brings onions to the market pay for 5 hours of parking?", ["30"], "F05-1 F05-2"),
    ("en", "version", "For how many days is a monthly entry pass valid now?", ["45"], "F06-1"),
    ("en", "version", "What does it cost at present to replace a lost entry pass?", ["150"], "F06-1"),
    ("en", "chart", "In which month did the most trucks enter the yard?", ["November|Nov"], "F05-3"),
    ("en", "chart", "How many hundred trucks entered the yard in July?", ["31|3100"], "F05-3"),
    ("en", "chart", "Which crop arrived in smaller quantity in 2025-26 than in the year before?", ["Tomato|Tomatoes"], "F07-2"),
    ("en", "chart", "What did people complain about most often in 2025-26?", ["Late payment"], "F07-3"),
    ("en", "chart", "What was the second most common cause of complaints in the market yard?", ["Wrong weight"], "F07-3"),
    ("en", G, "How much did the market yard spend on electricity?", ["76.5"], "F07-4"),
    ("en", G, "How much more did the market fee bring in than the rent of the cold store?", ["327.7"], "F07-4"),
    ("en", T, "How many tonnes of goods did the market yard receive in 2025-26?", ["118400|118.4"], "F07-1 F07-2"),
    ("en", "multi", "What monthly rent does a women's group pay for a shop in block B?", ["3150"], "F08-1 F08-2"),
    ("en", "multi", "How much deposit is paid for a shop in block C?", ["14400"], "F08-1 F08-2"),
    ("en", G, "On what date is the auction of the shops?", ["9 September"], "F08-3"),
    ("en", T, "What is the fine for throwing rubbish outside the bins a second time?", ["800"], "F09-1"),
    ("en", T, "What does a farmer pay for a bed in the rest house for one night?", ["40"], "F10-1"),
    ("en", "none", "What is the parking charge for a bus?", [], ""),
    ("en", "none", "What is the rent for a crate of apples in the cold store?", [], ""),
    ("en", "none", "What is the fine for smoking in the market yard?", [], ""),
    ("en", "none", "What salary does the operator of the weighbridge get?", [], ""),
    ("en", "none", "How many complaints about theft were received in 2025-26?", [], ""),
    ("hi", "version", "भरे हुए ट्रेलर को तौलने का शुल्क अभी कितना है?", ["270"], "F02-2"),
    ("hi", "version", "तौल की पर्ची अब कितने घंटे तक मान्य रहती है?", ["12|twelve"], "F02-1"),
    ("hi", G, "ठंडे गोदाम में आलू के एक क्रेट का महीने का किराया कितना है?", ["18"], "F03-2"),
    ("hi", T, "कूलिंग बंद होने से माल खराब हो जाए तो गोदाम बाज़ार मूल्य का कितने प्रतिशत तक देता है?", ["60"], "F03-3"),
    ("hi", T, "ठंडे गोदाम की बुकिंग करते समय कितने प्रतिशत अग्रिम देना होता है?", ["20"], "F03-1"),
    ("hi", G, "ठंडे गोदाम में कटे हुए फूल किस तापमान पर रखे जाते हैं?", ["4"], "F03-2"),
    ("hi", T, "मज़दूरों के दस्ताने कितने महीने में बदले जाते हैं?", ["3|three|तीन"], "F04-3"),
    ("hi", G, "ट्रक में एक बोरी चढ़ाने की मज़दूरी कितनी है?", ["7.20"], "F04-2"),
    ("hi", T, "मज़दूर का बैज कितने साल तक मान्य रहता है?", ["2|two|दो"], "F04-1"),
    ("hi", T, "काम पर घायल हुए मज़दूर को अधिक से अधिक कितने दिन तक पैसा मिलता है?", ["30"], "F04-3"),
    ("hi", T, "ड्राइवरों के विश्राम कक्ष में एक रात के बिस्तर का कितना पैसा लगता है?", ["70"], "F05-3"),
    ("hi", "version", "प्रवेश पास खो जाने पर अब कितना शुल्क लगता है?", ["150"], "F06-1"),
    ("hi", "chart", "दिसंबर में यार्ड में कितने सौ ट्रक आए?", ["52|5200"], "F05-3"),
    ("hi", "chart", "2025-26 में मंडी में कितने हज़ार टन प्याज़ आया?", ["41.5"], "F07-2"),
    ("hi", "chart", "2025-26 में गंदे शौचालय की कितनी शिकायतें आईं?", ["63"], "F07-3"),
    ("hi", T, "मंडी में कितने व्यापारियों के पास लाइसेंस है?", ["312"], "F07-1"),
    ("hi", G, "2025-26 में मरम्मत पर कितने लाख रुपये खर्च हुए?", ["121.7"], "F07-4"),
    ("hi", G, "दुकान का फ़ॉर्म जमा करने की आख़िरी तारीख क्या है?", ["28 August|28 अगस्त"], "F08-3"),
    ("hi", T, "दुकान किसी दूसरे को किराए पर देने पर कितना जुर्माना लगता है?", ["5000"], "F08-1"),
    ("hi", G, "ब्लॉक D की दुकान कितने वर्ग मीटर की है?", ["40"], "F08-2"),
    ("hi", T, "एक व्यक्ति ज़्यादा से ज़्यादा कितनी दुकानें रख सकता है?", ["2|two|दो"], "F08-1"),
    ("hi", "multi", "रात 12 बजे ट्रक से एक बोरी उतारने पर मज़दूर को कितने पैसे मिलते हैं?", ["8"], "F04-1 F04-2"),
    ("hi", T, "मंडी में सूखा कचरा किन दिनों में उठाया जाता है?", ["मंगलवार|Tuesday", "शुक्रवार|Friday"], "F09-1"),
    ("hi", T, "सड़ा हुआ माल कितने घंटे के अंदर हटाना होता है?", ["12"], "F09-2"),
    ("hi", T, "किसान विश्राम गृह में लगातार कितनी रात ठहर सकता है?", ["3|three|तीन"], "F10-1"),
    ("hi", T, "भोजनालय में एक थाली कितने रुपये की है?", ["35"], "F10-2"),
    ("hi", "none", "मंडी में पेट्रोल का भाव क्या है?", [], ""),
    ("hi", "none", "ठंडे गोदाम में केले के एक क्रेट का किराया कितना है?", [], ""),
    ("hi", "none", "यार्ड में साइकिल खड़ी करने का शुल्क कितना है?", [], ""),
    ("hi", "none", "मंडी के सुरक्षा गार्ड का वेतन कितना है?", [], ""),
]


def main() -> None:
    from suite.make_archive import page as hindi

    mc.FOOT = "SYNTHETIC SAMPLE - invented office, not a real notice"
    (HERE / "pages").mkdir(exist_ok=True)
    docs, truth = [], {}
    for d in DOCS:
        rng = random.Random(d["id"])
        for n, blocks in enumerate(d["pages"], 1):
            pen = mc.Pen(Path("C:/Windows/Fonts"))
            wide = mc.W - 2 * mc.M
            if n == 1:
                pen.text(OFFICE, mc.M, wide, 34, bold=True, gap=2, centre=True)
                pen.text(d["title"], mc.M, wide, 30, bold=True, gap=8, centre=True)
                y = pen.y
                pen.text(f"No. {d['number']}", mc.M, 500, gap=0)
                pen.y = y
                pen.text(f"Date: {d['date']}", mc.W - mc.M - 330, 330, gap=24)
            else:
                pen.text(f"{d['number']}   -   page {n}", mc.M, wide, 21, gap=14, fill=mc.GREY)
            mc.draw(blocks, pen, mc.M, wide, rng)
            assert pen.y < mc.H - 80, (d["id"], n)
            pen.y = mc.H - 62
            pen.text(mc.FOOT, mc.M, wide, 18, centre=True, fill=mc.GREY, serif=False)
            mc.wear(pen.img, d["look"], rng).save(HERE / "pages" / f"{d['id']}-{n}.jpg", quality=88)
            truth[f"{d['id']}-{n}"] = mc.printed(blocks)
        docs.append(dict(id=d["id"], family=d["family"], look=d["look"], pages=[f"{d['id']}-{n + 1}" for n in range(len(d["pages"]))]))
    for i, (look, pages) in HINDI.items():
        for n, blocks in enumerate(pages, 1):
            mc.wear(hindi(blocks).resize((mc.W, mc.H)), look, random.Random(f"{i}{n}")).save(HERE / "pages" / f"{i}-{n}.jpg", quality=88)
            truth[f"{i}-{n}"] = "\n".join(x for _, x in blocks)
        docs.append(dict(id=i, family=i, look=look, pages=[f"{i}-{n + 1}" for n in range(len(pages))]))
    family = {d["id"]: d["family"] for d in docs}
    qs = [dict(id=f"fresh{k:02d}", lang=lang, type=kind, question=q, must=[g.split("|") for g in must], pages=pages.split(), family=family[pages.split("-")[0]] if pages else f"fresh{k:02d}")
          for k, (lang, kind, q, must, pages) in enumerate(Q, 1)]
    for name, x in (("docs.json", docs), ("truth.json", truth), ("questions.json", qs)):
        (HERE / name).write_text(json.dumps(x, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    print(len(docs), "documents,", len(truth), "pages,", len(qs), "questions,", sum(q["lang"] == "hi" for q in qs), "in Hindi")


if __name__ == "__main__":
    main()
