"""The fourth new set: five offices whose prices are changed by rules. Everything is invented.

  python track2/fresh4/make_fresh4.py

Written on 26 December 2026 BEFORE system R was built, so that the questions could not be fitted to it. The rules are worded in more ways than in the sets before:
a fixed sum more or less, free of charge, at least, at most, one and a half times. No page of it was read by Patram before FROZEN.txt was written.
60 questions: 27 need a rule, 27 stand beside a rule that does not hold for the case or ask for something plain, 6 have no answer. 16 are in Hindi.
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
base.HERE, base.OFFICE = HERE, "Collector's Office, Sonapur"
doc = base.doc
doc("K01", "photo", "LIB/33/2026", "4 May 2026", "Public library: membership, loans and copies", [
    [h("Charges"), table([5, 3, 3], [["Service", "Charge (Rs)", "For"], ["Membership", "120", "one year"], ["Reading room seat", "15", "one day"], ["Photocopy", "2", "one page"], ["Lost card", "50", "one card"], ["Internet place", "30", "one hour"]], "Table 1: Charges"),
     p("A member may keep up to 3 books for 14 days.")],
    [h("Special cases"), p("Pupils under 16 years are members free of charge. Persons above 65 years pay Rs 40 less for the membership."),
     p("For a book that is brought back late, Rs 3 are paid for each day."), p("Colour copies cost four times the price of a black copy."),
     h("Opening hours"), p("The library is open from 9.15 am to 7.45 pm. It is closed on Mondays."), sign("Librarian")]])
doc("K02", "scan", "BUS/12/2026", "15 June 2026", "District buses: passes, tickets and parcels", [
    [h("Passes"), table([4, 3, 3], [["Pass", "Price (Rs)", "Valid for"], ["City pass", "400", "one month"], ["District pass", "950", "one month"], ["Day ticket", "60", "one day"], ["Airport bus", "150", "one trip"]], "Table 1: Passes and tickets"),
     table([4, 3], [["Parcel", "Price (Rs)"], ["Up to 5 kg", "45"], ["5 to 20 kg", "110"], ["20 to 40 kg", "210"]], "Table 2: Parcels")],
    [h("Who pays another price"), p("College students get the monthly passes at 60 per cent of the price. Persons with a disability travel free with a day ticket."),
     p("For the airport bus an extra Rs 25 is charged between 10 pm and 5 am."), p("Parcels with glass are charged one and a half times."),
     h("Lost property"), p("Things that were found are kept for 45 days at the main bus stand."), stamp("BUS SERVICE")]])
doc("K03", "forward", "SPT/07/2026", "22 July 2026", "Sports hall: hire of halls and courts", [
    [h("Rules for the hire"), p("Registered clubs pay 35 per cent less for the big hall. After 8 pm Rs 200 are added to the hire of any hall for light."),
     p("Who cancels less than 7 days before the date pays half of the hire."), p("Schools of the district use the small hall free of charge on working days."),
     h("Security"), p("A security deposit of Rs 2,500 is paid for the big hall. It is given back within 10 days.")],
    [h("Hire"), table([4, 3, 3], [["Place", "Hire (Rs)", "Per"], ["Big hall", "4,000", "day"], ["Small hall", "1,600", "day"], ["Badminton court", "140", "hour"], ["Table tennis", "80", "hour"], ["Changing room", "90", "day"]], "Table 1: Hire"), sign("Sports Officer")]])
doc("K04", "clean", "LAB/19/2026", "3 August 2026", "Soil and water laboratory: tests and fees", [
    [h("Fees"), table([5, 3, 3], [["Test", "Fee (Rs)", "Result after"], ["Soil, basic", "150", "6 days"], ["Soil, complete", "480", "11 days"], ["Drinking water", "320", "4 days"], ["Water for fields", "260", "5 days"], ["Fertiliser", "700", "15 days"]], "Table 1: Fees")],
    [h("Reductions and additions"), p("Farmers with less than 2 hectares pay one quarter of the fee for soil tests. Village councils pay nothing for a test of drinking water."),
     p("If the result is wanted within 2 days, the fee is doubled. If a sample is collected at the farm, Rs 90 are added."),
     p("Who brings more than 10 samples on one day gets 15 per cent off the total."), h("Samples"), p("A soil sample must weigh at least 500 g. Samples are taken from 9.30 am to 1 pm."), stamp("LABORATORY")]])
doc("K05", "scan", "FER/02/2026", "9 September 2026", "River ferry: fares and rules", [
    [h("Fares"), table([4, 3], [["Who or what", "Fare for one crossing (Rs)"], ["Grown-up person", "20"], ["Bicycle", "10"], ["Motorcycle", "35"], ["Car", "130"], ["Small truck", "340"], ["Cow or buffalo", "55"]], "Table 1: Fares")],
    [h("Other fares"), p("Children below 5 years cross without paying. Children from 5 to 12 years pay half of the fare of a grown-up person."),
     p("In the flood months July to September all fares rise by 30 per cent. A return ticket costs 1.8 times the single fare."),
     p("Trucks loaded with sand pay Rs 60 on top of the fare."), h("Times"), p("The first ferry leaves at 5.40 am, the last at 9.20 pm. A ferry carries at most 6 cars."), sign("Ferry Master")]])
R, G, T, N = "multi", "table", "text", "none"
base.Q[:] = [
    ("en", R, "What does the library membership cost for a man of 70 years?", ["80"], "K01-1 K01-2"),
    ("en", R, "What does one colour copy cost in the library?", ["8"], "K01-1 K01-2"),
    ("en", R, "How much is paid for a book that is brought back 6 days late?", ["18"], "K01-2"),
    ("en", R, "What does a girl of 12 pay for the membership of the library?", ["0|free|nothing"], "K01-2"),
    ("en", G, "What does a teacher of 40 years pay for the library membership?", ["120"], "K01-1"),
    ("en", G, "What does a black and white photocopy cost?", ["2"], "K01-1"),
    ("en", G, "What must be paid for a lost library card?", ["50"], "K01-1"),
    ("en", T, "How long may a member keep a book?", ["14"], "K01-1"),
    ("en", T, "On which day is the library closed?", ["Monday|Mondays"], "K01-2"),
    ("en", N, "What does it cost to borrow a film from the library?", [], ""),
    ("en", R, "What does a college student pay for a city pass?", ["240"], "K02-1 K02-2"),
    ("en", R, "What does a college student pay for a month with the district pass?", ["570"], "K02-1 K02-2"),
    ("en", R, "What does the airport bus cost at 11 pm?", ["175"], "K02-1 K02-2"),
    ("en", R, "What is charged for a parcel of 12 kg that holds glass?", ["165"], "K02-1 K02-2"),
    ("en", R, "What does a day on the bus cost for a person with a disability?", ["0|free|nothing"], "K02-2"),
    ("en", G, "What does a farmer pay for a city pass?", ["400"], "K02-1"),
    ("en", G, "What does the airport bus cost at noon?", ["150"], "K02-1"),
    ("en", G, "What does a parcel of 30 kg with books cost?", ["210"], "K02-1"),
    ("en", T, "For how many days are found things kept at the bus stand?", ["45"], "K02-2"),
    ("en", N, "What is the price of a bus pass for one year?", [], ""),
    ("en", R, "What does a registered club pay for the big hall for one day?", ["2600"], "K03-1 K03-2"),
    ("en", R, "What does the small hall cost for a day when it is used until 10 pm?", ["1800"], "K03-1 K03-2"),
    ("en", R, "How much must be paid when the hire of the small hall is cancelled 3 days before the date?", ["800"], "K03-1 K03-2"),
    ("en", R, "What does a school of the district pay for the small hall on a Tuesday?", ["0|free|nothing"], "K03-1"),
    ("en", G, "What does a family pay for the big hall for one day until 6 pm?", ["4000"], "K03-2"),
    ("en", G, "What does a badminton court cost for an hour in the morning?", ["140"], "K03-2"),
    ("en", G, "What does table tennis cost per hour for a registered club?", ["80"], "K03-2"),
    ("en", T, "How much security deposit is paid for the big hall?", ["2500"], "K03-1"),
    ("en", N, "What does the swimming pool of the sports hall cost?", [], ""),
    ("en", R, "What does a farmer with 1 hectare pay for a complete soil test?", ["120"], "K04-1 K04-2"),
    ("en", R, "What does a village council pay for testing drinking water?", ["0|free|nothing"], "K04-2"),
    ("en", R, "What is the fee for a fertiliser test if the result is wanted on the next day?", ["1400"], "K04-1 K04-2"),
    ("en", R, "What does a test of water for fields cost if the laboratory collects the sample at the farm?", ["350"], "K04-1 K04-2"),
    ("en", G, "What does a farmer with 9 hectares pay for a basic soil test?", ["150"], "K04-1"),
    ("en", G, "What does a hotel pay for a test of its drinking water?", ["320"], "K04-1"),
    ("en", G, "After how many days is the result of a complete soil test ready?", ["11"], "K04-1"),
    ("en", T, "How heavy must a soil sample be at least?", ["500"], "K04-2"),
    ("en", R, "What does a boy of 8 years pay for one crossing in March?", ["10"], "K05-1 K05-2"),
    ("en", R, "What does a car pay for one crossing in August?", ["169"], "K05-1 K05-2"),
    ("en", R, "What does a return ticket for a motorcycle cost in January?", ["63"], "K05-1 K05-2"),
    ("en", R, "What does a small truck loaded with sand pay for a crossing in December?", ["400"], "K05-1 K05-2"),
    ("en", G, "What does a car pay for one crossing in February?", ["130"], "K05-1"),
    ("en", G, "What does a small truck loaded with bricks pay for one crossing in May?", ["340"], "K05-1"),
    ("en", N, "What does a crossing cost for a bus?", [], ""),
    ("hi", R, "72 साल के व्यक्ति के लिए पुस्तकालय की सदस्यता कितने की है?", ["80"], "K01-1 K01-2"),
    ("hi", R, "कॉलेज के छात्र को जिला पास कितने में मिलता है?", ["570"], "K02-1 K02-2"),
    ("hi", R, "रात 11 बजे एयरपोर्ट बस का किराया कितना है?", ["175"], "K02-1 K02-2"),
    ("hi", R, "अगस्त में मोटरसाइकिल का नदी पार करने का किराया कितना है?", ["45.5"], "K05-1 K05-2"),
    ("hi", R, "एक हेक्टेयर ज़मीन वाले किसान को मिट्टी की साधारण जाँच के लिए कितना देना होता है?", ["37.5"], "K04-1 K04-2"),
    ("hi", R, "पंजीकृत क्लब को बड़े हॉल का एक दिन का किराया कितना देना होता है?", ["2600"], "K03-1 K03-2"),
    ("hi", G, "पुस्तकालय में इंटरनेट का एक घंटे का शुल्क कितना है?", ["30"], "K01-1"),
    ("hi", G, "3 किलो के पार्सल का किराया कितना है?", ["45"], "K02-1"),
    ("hi", G, "खाद की जाँच की फीस कितनी है?", ["700"], "K04-1"),
    ("hi", G, "नाव में साइकिल का किराया फरवरी में कितना है?", ["10"], "K05-1"),
    ("hi", G, "कपड़े बदलने के कमरे का एक दिन का किराया कितना है?", ["90"], "K03-2"),
    ("hi", T, "पहली नाव सुबह कितने बजे चलती है?", ["5.40|5:40"], "K05-2"),
    ("hi", T, "पुस्तकालय शाम को कितने बजे बंद होता है?", ["7.45|7:45"], "K01-2"),
    ("hi", T, "मिट्टी के नमूने दोपहर कितने बजे तक लिए जाते हैं?", ["1 pm|1:00|1.00|1 बजे"], "K04-2"),
    ("hi", N, "प्रयोगशाला में दूध की जाँच की फीस कितनी है?", [], ""),
    ("hi", N, "नाव पर खाने की थाली कितने की है?", [], ""),
]

if __name__ == "__main__":
    base.main()
