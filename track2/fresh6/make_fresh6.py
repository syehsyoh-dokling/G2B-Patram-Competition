"""The sixth new set: six offices whose prices are changed by rules, one of them with a document in Hindi. Everything is invented.

  python track2/fresh6/make_fresh6.py

Written on 27 December 2026 after system V had brought nothing on set 5 and had been repaired. No page of it was read by Patram before FROZEN.txt was written.
66 questions: 26 need a rule, 32 stand beside a rule that does not hold for the case or ask for something plain, 8 have no answer. 26 are in Hindi.
"""
from __future__ import annotations

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent / "fresh"), str(HERE.parents[1]), str(HERE.parent / "corpus")]
import make_fresh as base  # noqa: E402
from content import h, p, sign, stamp, table  # noqa: E402

base.DOCS.clear()
base.HERE, base.OFFICE = HERE, "District Administration, Ratangarh"
doc = base.doc
doc("W01", "photo", "MUS/06/2026", "7 April 2026", "District museum: entry, guide and planetarium", [
    [h("Entry"), table([5, 3, 3], [["Ticket", "Price (Rs)", "Valid for"], ["Grown-up", "70", "one day"], ["Pupil", "25", "one day"], ["Planetarium show", "90", "one show"], ["Audio guide", "55", "one day"], ["Yearly card", "420", "one year"]], "Table 1: Entry"),
     p("The museum is open from 9.45 am to 6.15 pm. It is closed on Mondays.")],
    [h("Special prices"), p("After 4 pm the ticket for a grown-up costs half. Teachers get the yearly card for Rs 120 less."),
     p("Classes of more than 30 pupils get 40 per cent off the pupil ticket. Blind persons enter free of charge."), h("Rules"),
     p("Who touches the paintings pays a fine of Rs 450. Bags are kept at the entrance for Rs 8."), sign("Keeper of the Museum")]])
doc("W02", "scan", "AGR/15/2026", "28 April 2026", "Machines for farmers: hire by the hour", [
    [h("Hire"), table([5, 3, 3], [["Machine", "Hire per hour (Rs)", "Deposit (Rs)"], ["Tractor", "640", "3,000"], ["Rotavator", "380", "1,500"], ["Seed drill", "290", "1,200"], ["Harvester", "1,900", "8,000"], ["Water pump", "110", "500"]], "Table 1: Hire of machines"),
     p("Machines are given out from 6 am to 10 am.")],
    [h("Who pays another price"), p("Farmers with less than 3 acres pay 30 per cent less. Farmer groups pay three quarters of the hire."),
     p("In the harvest months October and November the hire rises by 20 per cent."), p("For a driver Rs 85 are added per hour."),
     p("A machine that comes back late costs Rs 260 for each day."), h("Damage"), p("Damage must be reported within 24 hours. The office is on the ground floor of Block B."), stamp("AGRICULTURE OFFICE")]])
doc("W03", "forward", "AMB/02/2026", "13 May 2026", "Ambulances: charges and calls", [
    [h("Charges"), table([4, 3, 3], [["Distance", "Small ambulance (Rs)", "Large ambulance (Rs)"], ["Up to 10 km", "350", "700"], ["10 to 25 km", "620", "1,150"], ["25 to 60 km", "1,240", "2,300"]], "Table 1: Charges for one trip")],
    [h("Special cases"), p("Pregnant women are carried free of charge. Families with a ration card pay one quarter of the charge."),
     p("Between 9 pm and 5 am an extra Rs 150 is charged. If the ambulance waits more than 2 hours, Rs 200 are added."), h("Calls"),
     p("The number for calls is 4417. An ambulance reaches every place in the town within 18 minutes. The service has 14 ambulances."), sign("Chief Medical Officer")]])
doc("W04", "clean", "DRV/11/2026", "3 June 2026", "Municipal driving school: courses and tests", [
    [h("Courses"), table([5, 3, 3], [["Course", "Fee (Rs)", "Lessons"], ["Scooter", "1,400", "12"], ["Car", "4,800", "24"], ["Tractor driving", "3,600", "18"], ["Truck", "7,500", "32"], ["Extra lesson", "260", "1"]], "Table 1: Courses")],
    [h("Discounts and additions"), p("Women pay 15 per cent less for the scooter course. Unemployed persons under 25 years pay half of the fee."),
     p("Lessons on Sundays cost Rs 70 more. Who fails the test pays Rs 350 for a second test."), h("Conditions"),
     p("Pupils must be at least 18 years old. A learner's licence is needed on the first day. The course must be finished within 5 months."), stamp("DRIVING SCHOOL")]])
doc("W05", "photo", "FSH/08/2026", "19 June 2026", "Fish market: stalls, ice and cleaning", [
    [h("Special rules"), p("Members of the fishermen's society pay 25 per cent less for a stall. From the third stall on the rent is one and a half times as high."),
     p("In the closed season June to July the stall rent is halved."), h("Hours"), p("The market opens at 4.20 am and closes at 1 pm. Fish may not be sold on the street.")],
    [h("Charges"), table([4, 3, 3], [["Item", "Charge (Rs)", "Per"], ["Stall inside the hall", "180", "day"], ["Stall outside", "95", "day"], ["Ice", "6", "kg"], ["Cleaning of fish", "24", "kg"], ["Fish box", "40", "day"]], "Table 1: Charges"),
     p("Waste is collected at 2 pm. Who leaves waste behind pays Rs 380."), sign("Market Inspector")]])
base.HINDI = {"W06": ("scan", [
    [("h", "ज़िला प्रशासन, रतनगढ़"), ("p", "क्रमांक PSM/04/2026, दिनांक 2 अक्टूबर 2026"), ("h", "पशु मेला: प्रवेश और शुल्क"), ("p", "मेला 14 नवंबर से 19 नवंबर 2026 तक चलेगा।"),
     ("p", "गाय या भैंस का पंजीकरण शुल्क 75 रुपये है। बकरी का पंजीकरण शुल्क 30 रुपये है। ऊँट का पंजीकरण शुल्क 140 रुपये है।"), ("p", "चारे का एक गट्ठर 65 रुपये का मिलता है।")],
    [("h", "नियम"), ("p", "हर पशु के लिए टीके का प्रमाण पत्र ज़रूरी है। बिना प्रमाण पत्र के 900 रुपये का जुर्माना लगेगा।"),
     ("p", "पशु डॉक्टर सुबह 7 बजे से दोपहर 2 बजे तक मिलेंगे।"), ("p", "एक तंबू में 6 लोग ठहर सकते हैं। पानी मुफ़्त मिलेगा।")]])}
R, G, T, N = "multi", "table", "text", "none"
base.Q[:] = [
    ("en", R, "What does a grown-up pay for the museum at 5 pm?", ["35"], "W01-1 W01-2"),
    ("en", R, "What does a teacher pay for the yearly card of the museum?", ["300"], "W01-1 W01-2"),
    ("en", R, "What does each pupil pay when a class of 36 pupils visits the museum?", ["15"], "W01-1 W01-2"),
    ("en", R, "What does a blind man pay to enter the museum?", ["0|free|nothing"], "W01-2"),
    ("en", G, "What does a grown-up pay for the museum at 11 am?", ["70"], "W01-1"),
    ("en", G, "What does each pupil pay when a class of 18 pupils visits the museum?", ["25"], "W01-1"),
    ("en", G, "What does a nurse pay for the yearly card of the museum?", ["420"], "W01-1"),
    ("en", T, "What does it cost to leave a bag at the entrance of the museum?", ["8"], "W01-2"),
    ("en", N, "What does a boat trip of the museum cost?", [], ""),
    ("en", R, "What does a farmer with 2 acres pay for one hour with the tractor in April?", ["448"], "W02-1 W02-2"),
    ("en", R, "What does the seed drill cost per hour in October?", ["348"], "W02-1 W02-2"),
    ("en", R, "What does one hour with the rotavator cost with a driver?", ["465"], "W02-1 W02-2"),
    ("en", R, "What does a farmer group pay for one hour with the harvester in May?", ["1425"], "W02-1 W02-2"),
    ("en", G, "What does a farmer with 12 acres pay for one hour with the tractor in April?", ["640"], "W02-1"),
    ("en", G, "How much deposit is paid for the water pump?", ["500"], "W02-1"),
    ("en", T, "Within how many hours must damage be reported?", ["24"], "W02-2"),
    ("en", N, "What does it cost to hire a plough?", [], ""),
    ("en", R, "What does the small ambulance cost for 8 km at 11 pm?", ["500"], "W03-1 W03-2"),
    ("en", R, "What does a pregnant woman pay for the large ambulance?", ["0|free|nothing"], "W03-2"),
    ("en", R, "What does a family with a ration card pay for a trip of 40 km in the small ambulance?", ["310"], "W03-1 W03-2"),
    ("en", R, "What does a trip of 20 km in the large ambulance cost if it waits 3 hours?", ["1350"], "W03-1 W03-2"),
    ("en", G, "What does the small ambulance cost for 8 km at 3 pm?", ["350"], "W03-1"),
    ("en", G, "What does a trip of 50 km in the large ambulance cost?", ["2300"], "W03-1"),
    ("en", T, "How many ambulances does the service have?", ["14|fourteen"], "W03-2"),
    ("en", N, "What does a trip by helicopter cost?", [], ""),
    ("en", R, "What does a woman pay for the scooter course?", ["1190"], "W04-1 W04-2"),
    ("en", R, "What does an unemployed man of 21 years pay for the truck course?", ["3750"], "W04-1 W04-2"),
    ("en", R, "What does an extra lesson cost on a Sunday?", ["330"], "W04-1 W04-2"),
    ("en", G, "What does an extra lesson cost on a Thursday?", ["260"], "W04-1"),
    ("en", G, "What does an unemployed man of 41 years pay for the truck course?", ["7500"], "W04-1"),
    ("en", G, "How many lessons does the car course have?", ["24"], "W04-1"),
    ("en", T, "How old must a pupil of the driving school be at least?", ["18"], "W04-2"),
    ("en", N, "What does the course for a bus driver cost?", [], ""),
    ("en", R, "What does a member of the fishermen's society pay for a stall inside the hall in March?", ["135"], "W05-1 W05-2"),
    ("en", R, "What does a stall outside cost per day in July?", ["47.5"], "W05-1 W05-2"),
    ("en", G, "What does a stall outside cost per day in January?", ["95"], "W05-2"),
    ("en", G, "What does a restaurant pay for one kg of ice?", ["6"], "W05-2"),
    ("en", G, "What does it cost to have one kg of fish cleaned?", ["24"], "W05-2"),
    ("en", T, "What must be paid by a person who leaves waste behind in the fish market?", ["380"], "W05-2"),
    ("en", T, "At what time does the fish market open?", ["4.20|4:20"], "W05-1"),
    ("hi", R, "शाम 5 बजे संग्रहालय में एक वयस्क का टिकट कितने का है?", ["35"], "W01-1 W01-2"),
    ("hi", R, "शिक्षक को संग्रहालय का सालाना कार्ड कितने में मिलता है?", ["300"], "W01-1 W01-2"),
    ("hi", R, "अक्टूबर में ट्रैक्टर का एक घंटे का किराया कितना है?", ["768"], "W02-1 W02-2"),
    ("hi", R, "2 एकड़ ज़मीन वाले किसान को पानी के पंप का एक घंटे का किराया कितना देना होता है?", ["77"], "W02-1 W02-2"),
    ("hi", R, "रात 10 बजे छोटी एम्बुलेंस का 5 किलोमीटर का शुल्क कितना है?", ["500"], "W03-1 W03-2"),
    ("hi", R, "गर्भवती महिला को एम्बुलेंस के लिए कितने पैसे देने होते हैं?", ["0|free|nothing|मुफ़्त"], "W03-2"),
    ("hi", R, "महिलाओं के लिए स्कूटर के कोर्स की फीस कितनी है?", ["1190"], "W04-1 W04-2"),
    ("hi", R, "जून में हॉल के अंदर मछली की दुकान का एक दिन का किराया कितना है?", ["90"], "W05-1 W05-2"),
    ("hi", R, "रविवार को ड्राइविंग स्कूल में एक अतिरिक्त पाठ कितने का है?", ["330"], "W04-1 W04-2"),
    ("hi", G, "संग्रहालय में ऑडियो गाइड कितने का है?", ["55"], "W01-1"),
    ("hi", G, "मार्च में बीज बोने की मशीन का एक घंटे का किराया कितना है?", ["290"], "W02-1"),
    ("hi", G, "सुबह 10 बजे बड़ी एम्बुलेंस का 15 किलोमीटर का शुल्क कितना है?", ["1150"], "W03-1"),
    ("hi", G, "कार चलाने के कोर्स की फीस कितनी है?", ["4800"], "W04-1"),
    ("hi", G, "मछली बाज़ार में एक किलो बर्फ़ कितने की है?", ["6"], "W05-2"),
    ("hi", G, "ट्रक के कोर्स में कितने पाठ होते हैं?", ["32"], "W04-1"),
    ("hi", T, "संग्रहालय किस दिन बंद रहता है?", ["Monday|Mondays|सोमवार"], "W01-1"),
    ("hi", T, "संग्रहालय शाम को कितने बजे बंद होता है?", ["6.15|6:15"], "W01-1"),
    ("hi", T, "मशीन देर से लौटाने पर हर दिन कितने रुपये लगते हैं?", ["260"], "W02-2"),
    ("hi", T, "मछली बाज़ार दोपहर को कितने बजे बंद होता है?", ["1 pm|1:00|1.00|1 बजे"], "W05-1"),
    ("hi", T, "पशु मेले में बकरी का पंजीकरण शुल्क कितना है?", ["30"], "W06-1"),
    ("hi", T, "पशु मेला किस तारीख को शुरू होता है?", ["14 November|14 नवंबर"], "W06-1"),
    ("hi", T, "टीके के प्रमाण पत्र के बिना कितना जुर्माना लगता है?", ["900"], "W06-2"),
    ("hi", N, "संग्रहालय में चाय कितने की है?", [], ""),
    ("hi", N, "पशु मेले में घोड़े का पंजीकरण शुल्क कितना है?", [], ""),
    ("hi", N, "मछली बाज़ार में झींगा एक किलो कितने का है?", [], ""),
    ("hi", N, "ड्राइविंग स्कूल में नाव चलाने के कोर्स की फीस कितनी है?", [], ""),
]

if __name__ == "__main__":
    base.main()
