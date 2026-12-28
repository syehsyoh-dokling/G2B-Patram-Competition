"""The second new set for system M: a town office for water, pools, buses, animals and permits. Everything is invented.

  python track2/fresh2/make_fresh2.py

Written on 25 December 2026, after the repairs that followed the first set (fresh/) were finished. No page of it was read before FROZEN.txt was written.
Many questions need a rule from another page; for others such a rule stands in the document but does not hold for the case that is asked.
"""
from __future__ import annotations

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent / "fresh"), str(HERE.parents[1]), str(HERE.parent / "corpus")]
import make_fresh as base  # noqa: E402
from content import bar, h, line, p, sign, stamp, table  # noqa: E402

base.DOCS.clear()
base.HERE, base.OFFICE = HERE, "Town Office, Suryapet Road"
doc = base.doc


def pool(first, close, ticket, rows):
    return [[h("1. Opening hours"), p(f"{first} The pool is open from 6.30 am to {close} every day except Wednesday."),
             h("2. Tickets"), p(f"A ticket is good for {ticket} minutes. Children under five years enter free of charge."),
             h("3. Students"), p("Students who show their card pay 40 per cent less."), h("4. Lost keys"), p("A lost locker key costs Rs 175."), sign("Pool Manager")],
            [h("5. Prices"), table([4, 3, 3], [["Ticket", "Weekday (Rs)", "Weekend (Rs)"], *rows], "Table 1: Prices"), stamp("SPORTS CELL")]]


doc("G01", "clean", "POOL/11/2024", "4 November 2024", "Town swimming pool: hours and prices", pool("This notice holds until it is changed.", "7.30 pm", 60, [["Adult", "30", "45"], ["Child", "15", "20"], ["Ten visits", "260", "390"], ["Swimming class, one month", "700", "900"]]))
doc("G02", "scan", "POOL/02/2026", "9 February 2026", "Town swimming pool: hours and prices (new)", pool("This notice replaces notice No. POOL/11/2024.", "8.30 pm", 75, [["Adult", "35", "50"], ["Child", "20", "25"], ["Ten visits", "310", "440"], ["Swimming class, one month", "800", "1,050"]]), "G01")
doc("G03", "photo", "WTR/06/2026", "3 June 2026", "Water tankers and new water connections", [
    [h("Ordering a tanker"), p("A tanker is ordered by telephone before 11.00 am and comes on the same day. The order can be cancelled up to two hours before delivery."),
     h("Higher and lower charges"), p("For weddings and other private events the tanker charge is doubled. Schools and hospitals pay one quarter of the tanker charge."),
     h("Quality"), p("The water is tested every 14 days. The result hangs at the filling station.")],
    [h("Charges"), table([4, 3, 3], [["Tanker", "Within the town (Rs)", "Outside the town (Rs)"], ["3,000 litres", "360", "540"], ["6,000 litres", "640", "920"], ["10,000 litres", "980", "1,450"]], "Table 1: Tanker charge")],
    [h("New connections"), table([4, 3, 3], [["Pipe", "Connection fee (Rs)", "Monthly charge (Rs)"], ["15 mm", "2,200", "140"], ["20 mm", "3,600", "230"], ["25 mm", "5,400", "390"]], "Table 2: New connections"),
     p("The connection is made within 18 days. Homes below the poverty line pay 75 per cent less for the connection fee."), sign("Water Engineer")]])
doc("G04", "scan", "BUS/09/2025", "15 September 2025", "Town buses: fares, passes and luggage", [
    [h("Tickets"), p("The driver sells tickets. Travelling without a ticket costs a fine of Rs 220."), h("Night buses"), p("After 10.00 pm fares are 50 per cent higher."),
     h("Luggage"), p("One bag of up to 12 kg travels free. A bicycle is not carried.")],
    [h("Fares and passes"), table([4, 3, 3], [["Distance", "Fare (Rs)", "Monthly pass (Rs)"], ["Up to 4 km", "8", "260"], ["4 to 10 km", "14", "430"], ["10 to 20 km", "24", "720"], ["More than 20 km", "36", "980"]], "Table 1: Fares"),
     p("People above 65 years pay half the price of a monthly pass. A new pass card costs Rs 30.")],
    [h("Passengers"), line("Passengers in 2025", ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug"], {"Passengers": [212, 198, 236, 221, 187, 174, 245, 251]}, "thousand passengers"),
     h("Lost property"), p("Things found on a bus are kept for 40 days at the depot in Canal Street."), stamp("BUS DEPOT")]])
doc("G05", "clean", "BUS/09/2025-A", "20 January 2026", "Addendum and corrections to the notice on town buses", [
    [p("The notice on town buses, No. BUS/09/2025 dated 15 September 2025, is corrected as follows. The other parts remain in force."),
     ("list", ["Under Tickets, for 'a fine of Rs 220', read 'a fine of Rs 350'.", "Under Lost property, for 'kept for 40 days', read 'kept for 60 days'."]), stamp("CORRECTION"), sign("Transport Officer")]], "G04")
doc("G06", "forward", "VET/03/2026", "18 March 2026", "Animal clinic: treatment, vaccination and dog licences", [
    [h("Opening hours"), p("The clinic is open from Monday to Saturday from 8.30 am to 1.30 pm. In an emergency the doctor comes to the farm; for this visit Rs 150 is paid."),
     h("Dog licences"), p("Every dog older than 4 months needs a licence. It is valid for one year. For the second and every further dog the licence fee is three times as high.")],
    [h("Fees"), table([5, 3], [["Service", "Fee (Rs)"], ["Examination of a cow", "45"], ["Examination of a goat", "20"], ["Vaccination against rabies", "110"], ["Dog licence", "160"], ["Operation, small", "600"], ["Operation, large", "1,500"]], "Table 1: Fees"),
     p("Members of the milk cooperative get a discount of 20 per cent on operations.")],
    [h("Vaccination camps"), table([4, 4, 3], [["Village", "Date", "Animals expected"], ["Ambari", "6 April 2026", "340"], ["Belgaon", "9 April 2026", "275"], ["Chandpur", "13 April 2026", "410"], ["Dhanora", "17 April 2026", "190"]], "Table 2: Camps"), stamp("ANIMAL CLINIC")]])
doc("G07", "clean", "RPT/2026", "12 May 2026", "Annual report of the town office, 2025-26", [
    [h("Summary"), p("In 2025-26 the town had 86,300 residents and 19,450 homes. The office has 214 employees, of whom 78 are women. 1,120 new trees were planted along the canal."),
     h("Awards"), p("The town won the second prize for clean streets.")],
    [h("Permits"), bar("Permits given by the town office", ["Building", "Shop sign", "Street food", "Event", "Road closure"], {"2024-25": [310, 145, 88, 122, 37], "2025-26": [342, 131, 117, 149, 41]}, "permits")],
    [h("Where the water goes"), bar("Water used in 2025-26", ["Homes", "Factories", "Farms", "Schools", "Leaks"], {"Water": [46, 21, 13, 7, 17]}, "million litres a month"),
     p("The number of burst pipes fell from 73 to 52.")],
    [h("Spending"), table([5, 3, 3], [["Item", "2024-25 (Rs lakh)", "2025-26 (Rs lakh)"], ["Water supply", "318.5", "341.2"], ["Buses", "207.8", "226.4"], ["Street lights", "94.1", "71.6"], ["Swimming pool", "33.7", "38.9"], ["Animal clinic", "18.2", "24.5"]],
                               "Table 1: Spending")]])
doc("G08", "photo", "PER/05/2026", "27 May 2026", "Permits for events, street food and film work", [
    [h("How to apply"), p("The form is handed in at counter 6 at least 21 days before the event. The answer comes within 9 working days."),
     h("Fees that differ"), p("Charities pay half the permit fee. Applications that come late cost 30 per cent more."), h("Noise"), p("Loudspeakers are switched off at 9.45 pm.")],
    [h("Fees"), table([5, 3, 3], [["Permit", "Fee for a day (Rs)", "Longest time"], ["Street festival", "1,400", "3 days"], ["Food stall", "180", "30 days"], ["Film work", "4,200", "12 days"], ["Circus", "2,600", "20 days"]], "Table 1: Permits")],
    [h("Deposit"), p("A deposit of two days' permit fee is paid for a circus. It is returned within 16 days if the ground is clean."), h("Control"), p("Working without a permit costs a fine of Rs 7,500."), sign("Permit Officer")]])
base.HINDI = {"G09": ("scan", [
    [("h", "नगर कार्यालय, सूर्यापेट रोड"), ("p", "क्रमांक LIB/04/2026, दिनांक 2 अप्रैल 2026"), ("h", "नगर पुस्तकालय के नियम"), ("p", "पुस्तकालय सुबह 9 बजे से शाम 6 बजे तक खुला रहता है। सोमवार को पुस्तकालय बंद रहता है। सदस्यता शुल्क 120 रुपये प्रति वर्ष है। विद्यार्थियों के लिए सदस्यता मुफ़्त है।"),
     ("p", "एक सदस्य एक साथ पाँच किताबें ले सकता है। किताबें 21 दिन के भीतर लौटानी होती हैं। देर होने पर हर किताब के लिए 2 रुपये प्रति दिन देने होंगे।")],
    [("h", "कंप्यूटर कक्ष और वाचन कक्ष"), ("p", "कंप्यूटर कक्ष में 14 कंप्यूटर हैं। एक घंटे का शुल्क 15 रुपये है। एक पन्ना छापने के 3 रुपये लगते हैं।"), ("p", "वाचन कक्ष में 60 लोग बैठ सकते हैं। किताब खो जाने पर उसकी कीमत और 50 रुपये देने होंगे।")]]),
    "G10": ("clean", [
    [("h", "नगर कार्यालय, सूर्यापेट रोड"), ("p", "क्रमांक GAR/01/2026, दिनांक 22 जनवरी 2026"), ("h", "नगर उद्यान और पौधशाला"), ("p", "नगर उद्यान सुबह 5 बजे से रात 8 बजे तक खुला रहता है। प्रवेश मुफ़्त है। नाव की सवारी का टिकट 25 रुपये का है और सवारी 20 मिनट की होती है।"),
     ("p", "उद्यान में आग जलाना और पतंग उड़ाना मना है। फूल तोड़ने पर 90 रुपये का जुर्माना है।")],
    [("h", "पौधशाला"), ("p", "पौधशाला में नीम का पौधा 12 रुपये, आम का पौधा 55 रुपये और गुलाब का पौधा 18 रुपये में मिलता है। हर परिवार को साल में दो पौधे मुफ़्त मिलते हैं।"), ("p", "पौधे मंगलवार और शनिवार को मिलते हैं। खाद की एक बोरी 70 रुपये की है।")]])}
T, G, M, V, C, N = "text", "table", "multi", "version", "chart", "none"
base.Q[:] = [
    ("en", V, "Until what time is the swimming pool open now?", ["8.30|8:30"], "G02-1"),
    ("en", V, "What does an adult pay at present for the pool on a weekend?", ["50"], "G02-2"),
    ("en", M, "What does a student pay now for one month of swimming class on weekdays?", ["480"], "G02-1 G02-2"),
    ("en", M, "What does a student with a card pay today for ten visits to the pool on weekdays?", ["186"], "G02-1 G02-2"),
    ("en", V, "How many minutes can a visitor stay in the pool with one ticket now?", ["75"], "G02-1"),
    ("en", T, "What has to be paid for a lost locker key at the pool?", ["175"], "G02-1 G01-1"),
    ("en", M, "How much does a tanker of 6,000 litres within the town cost for a wedding?", ["1280"], "G03-1 G03-2"),
    ("en", M, "What does a hospital in the town pay for a tanker of 10,000 litres?", ["245"], "G03-1 G03-2"),
    ("en", G, "What does a tanker with 3,000 litres cost for a home outside the town?", ["540"], "G03-2"),
    ("en", T, "How often is the tanker water tested?", ["14"], "G03-1"),
    ("en", M, "What connection fee does a home below the poverty line pay for a 20 mm pipe?", ["900"], "G03-3"),
    ("en", G, "What is the monthly charge for a 25 mm water pipe?", ["390"], "G03-3"),
    ("en", M, "What does a bus trip of 7 km cost at 11 pm?", ["21"], "G04-1 G04-2"),
    ("en", G, "What is the fare for a trip of 15 km at noon?", ["24"], "G04-2"),
    ("en", M, "How much does a woman of 70 years pay for a monthly bus pass for 10 to 20 km?", ["360"], "G04-2"),
    ("en", V, "What fine is due now for travelling without a ticket on a town bus?", ["350"], "G05-1"),
    ("en", V, "For how many days are things found on a bus kept now?", ["60"], "G05-1"),
    ("en", C, "In which month of 2025 did the buses carry the fewest passengers?", ["June|Jun"], "G04-3"),
    ("en", C, "How many thousand passengers took the bus in March?", ["236"], "G04-3"),
    ("en", M, "What is the licence fee for a family's second dog?", ["480"], "G06-1 G06-2"),
    ("en", G, "What does the licence for a family's only dog cost?", ["160"], "G06-2"),
    ("en", M, "What does a member of the milk cooperative pay for a large operation?", ["1200"], "G06-2"),
    ("en", G, "On which date is the vaccination camp in Chandpur?", ["13 April"], "G06-3"),
    ("en", G, "Which village expects the fewest animals at its camp?", ["Dhanora"], "G06-3"),
    ("en", T, "How many women work in the town office?", ["78"], "G07-1"),
    ("en", C, "Which kind of permit was given less often in 2025-26 than in the year before?", ["Shop sign"], "G07-2"),
    ("en", C, "How many million litres of water a month are lost through leaks?", ["17"], "G07-3"),
    ("en", G, "How much did the town spend on street lights in 2025-26?", ["71.6"], "G07-4"),
    ("en", G, "By how many lakh rupees did spending on buses rise?", ["18.6"], "G07-4"),
    ("en", M, "What does a charity pay per day for a street festival?", ["700"], "G08-1 G08-2"),
    ("en", M, "What does a permit for film work cost per day if the application comes late?", ["5460"], "G08-1 G08-2"),
    ("en", M, "How much deposit is paid for a circus?", ["5200"], "G08-2 G08-3"),
    ("en", G, "What is the permit fee for a circus for one day?", ["2600"], "G08-2"),
    ("en", T, "At what time must loudspeakers be switched off?", ["9.45|9:45"], "G08-1"),
    ("en", M, "How many days before an event must the form be handed in, and what is the fine for working without a permit?", ["21", "7500"], "G08-1 G08-3"),
    ("en", T, "How many books may a library member borrow at the same time?", ["5|five"], "G09-1"),
    ("en", T, "How much does a mango plant cost at the town nursery?", ["55"], "G10-2"),
    ("en", N, "What does it cost to rent a towel at the pool?", [], ""),
    ("en", N, "What is the fee for examining a horse at the clinic?", [], ""),
    ("en", N, "What is the bus fare to the airport?", [], ""),
    ("en", N, "How much does the town mayor earn?", [], ""),
    ("hi", V, "सप्ताह के दिनों में बच्चे के लिए स्विमिंग पूल का टिकट अभी कितने का है?", ["20"], "G02-2"),
    ("hi", T, "स्विमिंग पूल किस दिन बंद रहता है?", ["Wednesday|बुधवार"], "G02-1 G01-1"),
    ("hi", G, "शहर के अंदर 10,000 लीटर के पानी के टैंकर का शुल्क कितना है?", ["980"], "G03-2"),
    ("hi", T, "पानी का नया कनेक्शन कितने दिन में लग जाता है?", ["18"], "G03-3"),
    ("hi", G, "15 मिमी पाइप के नए कनेक्शन का शुल्क कितना है?", ["2200"], "G03-3"),
    ("hi", M, "शादी के लिए शहर के अंदर 3,000 लीटर का टैंकर कितने में मिलेगा?", ["720"], "G03-1 G03-2"),
    ("hi", G, "4 किलोमीटर तक का बस किराया कितना है?", ["8"], "G04-2"),
    ("hi", T, "बस में कितने किलो तक का सामान मुफ़्त ले जा सकते हैं?", ["12"], "G04-1"),
    ("hi", V, "बिना टिकट बस में यात्रा करने पर अब कितना जुर्माना है?", ["350"], "G05-1"),
    ("hi", C, "अगस्त में कितने हज़ार यात्रियों ने बस से यात्रा की?", ["251"], "G04-3"),
    ("hi", G, "बकरी की जाँच की फीस कितनी है?", ["20"], "G06-2"),
    ("hi", G, "रेबीज़ के टीके के कितने रुपये लगते हैं?", ["110"], "G06-2"),
    ("hi", T, "कितने महीने से बड़े कुत्ते के लिए लाइसेंस ज़रूरी है?", ["4|four|चार"], "G06-1"),
    ("hi", G, "बेलगाँव में टीकाकरण शिविर किस तारीख को है?", ["9 April|9 अप्रैल"], "G06-3"),
    ("hi", T, "इमरजेंसी में डॉक्टर को खेत पर बुलाने के कितने पैसे लगते हैं?", ["150"], "G06-1"),
    ("hi", T, "2025-26 में नगर में कितने लोग रहते थे?", ["86300"], "G07-1"),
    ("hi", T, "नहर के किनारे कितने नए पेड़ लगाए गए?", ["1120"], "G07-1"),
    ("hi", C, "2025-26 में इमारत बनाने के कितने परमिट दिए गए?", ["342"], "G07-2"),
    ("hi", C, "घरों में हर महीने कितने मिलियन लीटर पानी इस्तेमाल होता है?", ["46"], "G07-3"),
    ("hi", G, "2025-26 में पशु चिकित्सालय पर कितने लाख रुपये खर्च हुए?", ["24.5"], "G07-4"),
    ("hi", G, "खाने की दुकान (फूड स्टॉल) के परमिट की एक दिन की फीस कितनी है?", ["180"], "G08-2"),
    ("hi", T, "परमिट के आवेदन का जवाब कितने दिन में मिलता है?", ["9"], "G08-1"),
    ("hi", G, "सर्कस अधिक से अधिक कितने दिन चल सकता है?", ["20"], "G08-2"),
    ("hi", T, "बिना परमिट काम करने पर कितना जुर्माना लगता है?", ["7500"], "G08-3"),
    ("hi", T, "पुस्तकालय की सालाना सदस्यता का शुल्क कितना है?", ["120"], "G09-1"),
    ("hi", T, "किताब कितने दिन में लौटानी होती है?", ["21"], "G09-1"),
    ("hi", T, "कंप्यूटर कक्ष में एक घंटे के कितने रुपये लगते हैं?", ["15"], "G09-2"),
    ("hi", T, "उद्यान में फूल तोड़ने पर कितना जुर्माना है?", ["90"], "G10-1"),
    ("hi", T, "पौधशाला से पौधे किन दिनों में मिलते हैं?", ["मंगलवार|Tuesday", "शनिवार|Saturday"], "G10-2"),
    ("hi", T, "नाव की सवारी कितने मिनट की होती है?", ["20"], "G10-1"),
    ("hi", N, "नगर में हेलमेट न पहनने पर कितना जुर्माना है?", [], ""),
    ("hi", N, "पौधशाला में नारियल का पौधा कितने का है?", [], ""),
    ("hi", N, "नगर के अस्पताल में कितने डॉक्टर हैं?", [], ""),
    ("hi", N, "टैक्सी का किराया कितना है?", [], ""),
]

if __name__ == "__main__":
    base.main()
