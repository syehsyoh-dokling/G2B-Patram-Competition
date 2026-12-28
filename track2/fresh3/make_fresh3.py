"""The third new set for system M: only rules. A school, a camp site, a cement depot and a health centre. Everything is invented.

  python track2/fresh3/make_fresh3.py

Written on 25 December 2026, after the repairs that followed the second set (fresh2/). No page of it was read before FROZEN.txt was written.
18 questions need a rule that changes a printed amount. 18 others stand beside such a rule that does not hold for the case, or ask for something plain. 4 have no answer.
"""
from __future__ import annotations

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent / "fresh"), str(HERE.parents[1]), str(HERE.parent / "corpus")]
import make_fresh as base  # noqa: E402
from content import h, p, sign, stamp, table  # noqa: E402

base.DOCS.clear()
base.HINDI = {}
base.HERE, base.OFFICE = HERE, "District Service Centre, Navipur"
doc = base.doc
doc("H01", "scan", "SCH/21/2026", "11 May 2026", "School canteen and school transport: prices", [
    [h("Who pays less"), p("The second child of a family pays 15 per cent less for school transport. Children of soldiers pay half of the transport charge."),
     h("Late payment"), p("If the transport charge is paid after the 10th of the month, it is increased by 5 per cent."), h("Meals"), p("Teachers pay twice the price of a meal.")],
    [h("Prices"), table([4, 3, 3], [["Transport zone", "Monthly charge (Rs)", "Bus leaves at"], ["Zone A", "500", "7.40 am"], ["Zone B", "850", "7.15 am"], ["Zone C", "1,200", "6.50 am"]], "Table 1: Transport"),
     table([4, 3], [["Meal", "Price for a pupil (Rs)"], ["Breakfast", "24"], ["Lunch", "35"], ["Milk", "12"]], "Table 2: Canteen"), stamp("SCHOOL CELL")]])
doc("H02", "clean", "CMP/08/2026", "2 July 2026", "Camp site at the lake: prices and rules", [
    [h("Prices for a night"), table([4, 3, 3], [["Place", "Price for a night (Rs)", "Places"], ["Small tent", "180", "40"], ["Large tent", "300", "25"], ["Wooden hut", "1,500", "12"], ["Caravan", "450", "8"]], "Table 1: Prices")],
    [h("Rules"), p("From April to June prices are 20 per cent higher. Groups of more than 15 persons get a rebate of 30 per cent."),
     h("Deposit"), p("A deposit of three nights' price is paid for a wooden hut. It is returned on the day of departure."),
     p("A deposit of 25 per cent of the price is paid when a caravan is booked by telephone."), h("Quiet hours"), p("It is quiet from 10.15 pm to 6.30 am. Dogs are kept on a lead."), sign("Camp Warden")]])
doc("H03", "photo", "CEM/14/2026", "19 August 2026", "Cement depot: prices, delivery and returns", [
    [h("Prices"), table([4, 3, 3], [["Goods", "Price (Rs)", "Unit"], ["Cement, grade 43", "360", "bag"], ["Cement, grade 53", "400", "bag"], ["River sand", "2,800", "load"], ["Gravel", "3,500", "load"], ["Steel rod, 12 mm", "720", "piece"]], "Table 1: Prices")],
    [h("Changes to the price"), p("Broken bags are sold at one third of the price. For sand and gravel that is fetched at night three times the price is asked."),
     p("Registered builders buy steel rods 10 per cent cheaper."), h("Delivery"), p("Delivery inside the district costs Rs 640. For places in the hills the delivery charge is 2.5 times as high."),
     h("Returns"), p("Unopened bags are taken back within 12 days.")]])
doc("H04", "forward", "HLT/05/2026", "7 September 2026", "Health centre: fees for tests and rooms", [
    [h("Fees"), table([5, 3], [["Service", "Fee (Rs)"], ["Blood test", "90"], ["X-ray", "240"], ["Room for one day", "450"], ["Plaster", "320"], ["Eye test", "60"]], "Table 1: Fees")],
    [h("Reductions and additions"), p("Pregnant women pay 60 per cent less for a blood test. On Sundays an X-ray costs 25 per cent more."),
     p("Patients with a health card pay one fifth of the fee for a plaster. After the seventh day the room costs half."), h("Hours"), p("The laboratory is open from 7.45 am to 12.15 pm. Results are given after 2 days."), sign("Head Nurse")]])
R, G, T, N = "multi", "table", "text", "none"
base.Q[:] = [
    ("en", R, "What does the transport of a family's second child in zone A cost per month?", ["425"], "H01-1 H01-2"),
    ("en", R, "What does a teacher pay for lunch in the canteen?", ["70"], "H01-1 H01-2"),
    ("en", R, "How much must be paid for zone C if the money comes on the 20th of the month?", ["1260"], "H01-1 H01-2"),
    ("en", R, "What is the monthly transport charge in zone C for the child of a soldier?", ["600"], "H01-1 H01-2"),
    ("en", G, "What does a pupil pay for lunch?", ["35"], "H01-2"),
    ("en", G, "What is the monthly transport charge for a family's first child in zone B?", ["850"], "H01-2"),
    ("en", G, "At what time does the bus for zone C leave?", ["6.50|6:50"], "H01-2"),
    ("en", R, "What does a large tent cost for one night in May?", ["360"], "H02-1 H02-2"),
    ("en", R, "What does a wooden hut cost per night for a group of 22 persons in September?", ["1050"], "H02-1 H02-2"),
    ("en", R, "How much deposit must be paid for a wooden hut?", ["4500"], "H02-1 H02-2"),
    ("en", R, "What deposit is due when somebody books a caravan for one night by telephone?", ["112.5"], "H02-1 H02-2"),
    ("en", G, "What does a small tent cost for one night in October?", ["180"], "H02-1"),
    ("en", G, "How many wooden huts are there on the camp site?", ["12"], "H02-1"),
    ("en", T, "From what time at night must it be quiet on the camp site?", ["10.15|10:15"], "H02-2"),
    ("en", R, "What does a broken bag of grade 43 cement cost?", ["120"], "H03-1 H03-2"),
    ("en", R, "What is asked for a load of river sand that is fetched at night?", ["8400"], "H03-1 H03-2"),
    ("en", R, "What does a registered builder pay for one steel rod?", ["648"], "H03-1 H03-2"),
    ("en", R, "What does delivery to a village in the hills cost?", ["1600"], "H03-2"),
    ("en", G, "What does an unbroken bag of grade 53 cement cost?", ["400"], "H03-1"),
    ("en", G, "What is the price of a load of gravel fetched in the morning?", ["3500"], "H03-1"),
    ("en", T, "What does delivery inside the district cost for a place in the plain?", ["640"], "H03-2"),
    ("en", T, "Within how many days can unopened bags be returned?", ["12"], "H03-2"),
    ("en", R, "What does a pregnant woman pay for a blood test?", ["36"], "H04-1 H04-2"),
    ("en", R, "What does an X-ray cost on a Sunday?", ["300"], "H04-1 H04-2"),
    ("en", R, "What does a patient with a health card pay for a plaster?", ["64"], "H04-1 H04-2"),
    ("en", R, "What does a room cost on the ninth day?", ["225"], "H04-1 H04-2"),
    ("en", G, "What does an X-ray cost on a Tuesday?", ["240"], "H04-1"),
    ("en", G, "What does a man pay for a blood test?", ["90"], "H04-1"),
    ("en", G, "What is the fee for an eye test?", ["60"], "H04-1"),
    ("en", N, "What does a night in a hammock cost at the camp site?", [], ""),
    ("en", N, "What is the price of a bag of lime at the depot?", [], ""),
    ("hi", R, "रविवार को एक्स-रे की फीस कितनी होती है?", ["300"], "H04-1 H04-2"),
    ("hi", R, "सैनिक के बच्चे के लिए ज़ोन A में स्कूल बस का मासिक शुल्क कितना है?", ["250"], "H01-1 H01-2"),
    ("hi", G, "आँखों की जाँच की फीस कितनी है?", ["60"], "H04-1"),
    ("hi", G, "ज़ोन B की स्कूल बस कितने बजे निकलती है?", ["7.15|7:15"], "H01-2"),
    ("hi", T, "जाँच की रिपोर्ट कितने दिन बाद मिलती है?", ["2|two|दो"], "H04-2"),
    ("hi", G, "अक्टूबर में बड़े तंबू का एक रात का किराया कितना है?", ["300"], "H02-1"),
    ("hi", G, "12 मिमी की लोहे की एक छड़ कितने की है?", ["720"], "H03-1"),
    ("hi", N, "स्वास्थ्य केंद्र में दाँत निकालने की फीस कितनी है?", [], ""),
    ("hi", N, "डिपो में ईंट का भाव क्या है?", [], ""),
]

if __name__ == "__main__":
    base.main()
