"""The fifth new set: six offices whose prices are changed by rules, one of them with a document in Hindi. Everything is invented.

  python track2/fresh5/make_fresh5.py

Written on 27 December 2026 for system V (t2/second.py). No page of it was read by Patram before FROZEN.txt was written.
70 questions: 26 need a rule, 34 stand beside a rule that does not hold for the case or ask for something plain, 10 have no answer. 25 are in Hindi.
"""
from __future__ import annotations

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parent / "fresh"), str(HERE.parents[1]), str(HERE.parent / "corpus")]
import make_fresh as base  # noqa: E402
from content import h, p, sign, stamp, table  # noqa: E402

base.DOCS.clear()
base.HERE, base.OFFICE = HERE, "Municipal Office, Chandanpur"
doc = base.doc
doc("M01", "scan", "ZOO/14/2026", "11 April 2026", "City zoo: tickets, rides and visiting hours", [
    [h("Tickets"), table([5, 3, 3], [["Ticket", "Price (Rs)", "For"], ["Adult", "80", "one day"], ["Child", "30", "one day"], ["Camera", "60", "one day"], ["Battery car", "45", "one ride"], ["Boat on the lake", "110", "half an hour"]], "Table 1: Tickets"),
     p("The zoo is open from 8.30 am to 5.15 pm. It is closed on Tuesdays.")],
    [h("Who pays another price"), p("On Sundays and Saturdays an adult ticket costs 25 per cent more. Groups of more than 20 persons get 15 per cent off the adult ticket."),
     p("Persons above 60 years pay half of the adult ticket. Children below 4 years enter free of charge."), h("Rules"),
     p("Who feeds the animals pays a fine of Rs 700. A lost locker key costs Rs 130."), p("The aquarium is closed for repair until 30 June 2026."), sign("Curator")]])
doc("M02", "photo", "PRK/21/2026", "2 May 2026", "Parking at the railway station", [
    [h("Special cases"), p("Between 11 pm and 6 am the parking charge is doubled. Vehicles of persons with a disability park free of charge."),
     p("Who loses the parking slip pays Rs 90 on top of the charge."), h("Monthly passes"), p("Railway staff pay 40 per cent less for a monthly pass. A pass is valid for one vehicle only.")],
    [h("Charges"), table([4, 3, 3], [["Vehicle", "Up to 4 hours (Rs)", "Monthly pass (Rs)"], ["Bicycle", "5", "90"], ["Motorcycle", "15", "300"], ["Car", "40", "950"], ["Minibus", "75", "1,700"]], "Table 1: Parking charges"),
     p("The car park has 340 places for cars and 620 for motorcycles. A vehicle left for more than 15 days is towed away."), stamp("STATION OFFICE")]])
doc("M03", "forward", "CRE/05/2026", "19 May 2026", "Day care centre for small children: fees and hours", [
    [h("Fees"), table([5, 3, 3], [["Service", "Fee (Rs)", "Per"], ["Full day", "2,400", "month"], ["Half day", "1,500", "month"], ["Lunch", "600", "month"], ["Single day", "160", "day"]], "Table 1: Fees")],
    [h("Reductions and additions"), p("For the second child of a family the fee is 30 per cent lower. Mothers who work at the municipality pay Rs 500 less for the full day."),
     p("If a child is collected after 6.30 pm, an extra Rs 75 is charged for that day."), p("If the fee is paid after the 7th of the month, it is increased by 10 per cent."), h("Places"),
     p("The centre takes children from 1 to 5 years and has 48 places. A deposit of Rs 1,000 is paid at the start and is given back at the end."), sign("Matron")]])
doc("M04", "clean", "NUR/09/2026", "8 June 2026", "Plant nursery: saplings, compost and delivery", [
    [h("Prices"), table([5, 3, 3], [["Article", "Price (Rs)", "Unit"], ["Mango sapling", "65", "each"], ["Neem sapling", "20", "each"], ["Rose plant", "35", "each"], ["Compost", "240", "bag of 40 kg"], ["Clay pot, large", "85", "each"], ["Grass seed", "310", "kg"]], "Table 1: Prices")],
    [h("Special prices"), p("Schools get neem saplings free of charge. Who buys more than 50 saplings gets 20 per cent off."),
     p("In the planting months June to August all saplings cost 10 per cent less."), h("Delivery"),
     p("Delivery within the city costs Rs 180. For places more than 12 km away the delivery charge is one and a half times as high."), p("A sapling that dies within 30 days is replaced once."), stamp("NURSERY")]])
doc("M05", "photo", "HAL/17/2026", "24 July 2026", "Guest house of the municipality: rooms and meals", [
    [h("Rooms"), table([4, 3, 3], [["Room", "Price per night (Rs)", "Beds"], ["Single room", "550", "1"], ["Double room", "850", "2"], ["Family room", "1,300", "4"], ["Dormitory bed", "140", "1"]], "Table 1: Rooms"),
     p("Rooms are given from 1 pm and must be left by 10.30 am.")],
    [h("Special cases"), p("Officers on duty pay one third of the price of a single room. From the fifth night on the room costs 20 per cent less."),
     p("In December and January Rs 60 are added per night for heating."), p("Who cancels less than 3 days before arrival pays the price of one night."), h("Meals"),
     table([4, 3], [["Meal", "Price (Rs)"], ["Breakfast", "50"], ["Lunch", "95"], ["Dinner", "115"], ["Tea", "12"]], "Table 2: Meals"), sign("Manager")]])
base.HINDI = {"M06": ("scan", [
    [("h", "नगर कार्यालय, चंदनपुर"), ("p", "क्रमांक SKP/08/2026, दिनांक 12 अगस्त 2026"), ("h", "सिलाई और कंप्यूटर प्रशिक्षण केंद्र"), ("p", "सिलाई का कोर्स 4 महीने का है और उसकी फीस 1,800 रुपये है।"),
     ("p", "कंप्यूटर का कोर्स 6 महीने का है और उसकी फीस 3,200 रुपये है।"), ("p", "फॉर्म की कीमत 25 रुपये है। आवेदन की अंतिम तारीख 5 सितंबर 2026 है।")],
    [("h", "छूट और नियम"), ("p", "विधवा महिलाओं से सिलाई के कोर्स की फीस नहीं ली जाती।"), ("p", "केंद्र सुबह 9:30 बजे खुलता है और शाम 5:45 बजे बंद होता है। रविवार को केंद्र बंद रहता है।"),
     ("p", "एक कक्षा में 22 छात्र बैठते हैं। पहचान पत्र खोने पर 55 रुपये देने होंगे।")]])}
R, G, T, N = "multi", "table", "text", "none"
base.Q[:] = [
    ("en", R, "What does an adult ticket for the zoo cost on a Sunday?", ["100"], "M01-1 M01-2"),
    ("en", R, "What does a man of 66 years pay to enter the zoo on a Monday?", ["40"], "M01-1 M01-2"),
    ("en", R, "What does the zoo cost for a child of 2 years?", ["0|free|nothing"], "M01-2"),
    ("en", R, "What does each adult pay when a group of 30 persons visits the zoo on a Thursday?", ["68"], "M01-1 M01-2"),
    ("en", G, "What does an adult ticket for the zoo cost on a Wednesday?", ["80"], "M01-1"),
    ("en", G, "What does a woman of 45 years pay for a day in the zoo on a Friday?", ["80"], "M01-1"),
    ("en", G, "What does a boat ride on the lake cost?", ["110"], "M01-1"),
    ("en", T, "What is the fine for feeding the animals?", ["700"], "M01-2"),
    ("en", T, "On which day is the zoo closed?", ["Tuesday|Tuesdays"], "M01-1"),
    ("en", N, "What does an elephant ride cost in the zoo?", [], ""),
    ("en", R, "What does it cost to park a car for 3 hours at 2 am at the station?", ["80"], "M02-1 M02-2"),
    ("en", R, "What does a person with a disability pay for parking a car at the station?", ["0|free|nothing"], "M02-1"),
    ("en", R, "What does a railway clerk pay for a monthly pass for a motorcycle?", ["180"], "M02-1 M02-2"),
    ("en", R, "What must a driver pay who parked a minibus for 2 hours in the afternoon and lost the slip?", ["165"], "M02-1 M02-2"),
    ("en", G, "What does it cost to park a car for 3 hours at 4 pm at the station?", ["40"], "M02-2"),
    ("en", G, "What does a teacher pay for a monthly parking pass for a car?", ["950"], "M02-2"),
    ("en", G, "How many places for motorcycles does the car park have?", ["620"], "M02-2"),
    ("en", T, "After how many days is a vehicle towed away?", ["15|fifteen"], "M02-2"),
    ("en", N, "What does a truck pay for parking at the station?", [], ""),
    ("en", R, "What is the monthly fee for the full day for the second child of a family?", ["1680"], "M03-1 M03-2"),
    ("en", R, "What does a mother who works at the municipality pay per month for the full day?", ["1900"], "M03-1 M03-2"),
    ("en", R, "How much is paid for the half day if the money comes on the 12th of the month?", ["1650"], "M03-1 M03-2"),
    ("en", R, "What does a single day cost if the child is collected at 7 pm?", ["235"], "M03-1 M03-2"),
    ("en", G, "How much is paid for the half day if the money comes on the 3rd of the month?", ["1500"], "M03-1"),
    ("en", G, "What does a single day cost if the child is collected at 5 pm?", ["160"], "M03-1"),
    ("en", G, "What does lunch cost per month in the day care centre?", ["600"], "M03-1"),
    ("en", T, "How much deposit is paid at the start in the day care centre?", ["1000"], "M03-2"),
    ("en", N, "What does the day care centre charge for a night?", [], ""),
    ("en", R, "What does a school pay for neem saplings?", ["0|free|nothing"], "M04-2"),
    ("en", R, "What does one mango sapling cost in July?", ["58.5"], "M04-1 M04-2"),
    ("en", R, "What does delivery cost to a village 20 km away?", ["270"], "M04-2"),
    ("en", R, "What does one neem sapling cost for a farmer who buys 80 saplings in February?", ["16"], "M04-1 M04-2"),
    ("en", G, "What does one mango sapling cost in November?", ["65"], "M04-1"),
    ("en", G, "What does a hotel pay for one neem sapling in March?", ["20"], "M04-1"),
    ("en", G, "How heavy is a bag of compost?", ["40"], "M04-1"),
    ("en", G, "What does a large clay pot cost?", ["85"], "M04-1"),
    ("en", N, "What does a banana plant cost in the nursery?", [], ""),
    ("en", R, "What does an officer on duty pay for a single room for one night in May?", ["183.33|183.3|183"], "M05-1 M05-2"),
    ("en", R, "What does a double room cost for one night in December?", ["910"], "M05-1 M05-2"),
    ("en", R, "What does a family room cost on the seventh night in June?", ["1040"], "M05-1 M05-2"),
    ("en", G, "What does a double room cost for one night in September?", ["850"], "M05-1"),
    ("en", G, "What does a family room cost on the second night in June?", ["1300"], "M05-1"),
    ("en", T, "By what time must a room be left?", ["10.30|10:30"], "M05-1"),
    ("en", G, "What does dinner cost in the guest house?", ["115"], "M05-2"),
    ("en", N, "What does it cost to wash a shirt in the guest house?", [], ""),
    ("hi", R, "रविवार को चिड़ियाघर में एक बड़े आदमी का टिकट कितने का है?", ["100"], "M01-1 M01-2"),
    ("hi", R, "68 साल के आदमी को चिड़ियाघर का टिकट सोमवार को कितने में मिलेगा?", ["40"], "M01-1 M01-2"),
    ("hi", R, "रात 1 बजे स्टेशन पर मोटरसाइकिल की पार्किंग का शुल्क कितना है?", ["30"], "M02-1 M02-2"),
    ("hi", R, "परिवार के दूसरे बच्चे के लिए आधे दिन की मासिक फीस कितनी है?", ["1050"], "M03-1 M03-2"),
    ("hi", R, "जुलाई में नीम का एक पौधा कितने का है?", ["18"], "M04-1 M04-2"),
    ("hi", R, "जनवरी में सिंगल कमरे का एक रात का किराया कितना है?", ["610"], "M05-1 M05-2"),
    ("hi", R, "विधवा महिला को सिलाई के कोर्स के लिए कितनी फीस देनी होती है?", ["0|free|nothing|मुफ़्त|नहीं"], "M06-2"),
    ("hi", G, "चिड़ियाघर में कैमरे का टिकट कितने का है?", ["60"], "M01-1"),
    ("hi", G, "स्टेशन पर साइकिल का मासिक पास कितने का है?", ["90"], "M02-2"),
    ("hi", G, "दिसंबर में आम का एक पौधा कितने का मिलता है?", ["65"], "M04-1"),
    ("hi", G, "घास के बीज एक किलो कितने के हैं?", ["310"], "M04-1"),
    ("hi", G, "अतिथि गृह में नाश्ता कितने का है?", ["50"], "M05-2"),
    ("hi", G, "अगस्त में डबल कमरे का एक रात का किराया कितना है?", ["850"], "M05-1"),
    ("hi", T, "चिड़ियाघर शाम को कितने बजे बंद होता है?", ["5.15|5:15"], "M01-1"),
    ("hi", T, "चिड़ियाघर में लॉकर की चाबी खोने पर कितने पैसे देने होते हैं?", ["130"], "M01-2"),
    ("hi", T, "मरे हुए पौधे को कितने दिन के अंदर बदला जाता है?", ["30|thirty|तीस"], "M04-2"),
    ("hi", T, "कंप्यूटर के कोर्स की फीस कितनी है?", ["3200"], "M06-1"),
    ("hi", T, "सिलाई का कोर्स कितने महीने का है?", ["4|four|चार"], "M06-1"),
    ("hi", T, "प्रशिक्षण केंद्र में आवेदन की अंतिम तारीख क्या है?", ["5 September|5 सितंबर|05-09-2026"], "M06-1"),
    ("hi", T, "प्रशिक्षण केंद्र किस दिन बंद रहता है?", ["Sunday|रविवार"], "M06-2"),
    ("hi", N, "चिड़ियाघर में घोड़े की सवारी कितने की है?", [], ""),
    ("hi", N, "नर्सरी में केले का पौधा कितने का है?", [], ""),
    ("hi", N, "स्टेशन पर ट्रक की पार्किंग का शुल्क कितना है?", [], ""),
    ("hi", N, "अतिथि गृह में दूध का एक गिलास कितने का है?", [], ""),
    ("hi", N, "प्रशिक्षण केंद्र में ड्राइविंग के कोर्स की फीस कितनी है?", [], ""),
]

if __name__ == "__main__":
    base.main()
