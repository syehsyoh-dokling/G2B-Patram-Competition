"""Content of the synthetic corpus: circulars and notices of an INVENTED district office, with questions.

Everything here is made up: the office, the schemes, the numbers. No real person or body is named.

DOCS    list of documents; every page is a list of blocks (see render.py for the block types)
QUESTIONS  list of questions with gold answer and gold pages, written BEFORE any model was run

Gold answers use groups of alternatives: every group must be matched by one of its alternatives.
"""
from __future__ import annotations

OFFICE = "District Citizen Services Office, Suryapur"
DOCS: list[dict] = []
QUESTIONS: list[dict] = []


def doc(doc_id, split, kind, number, date, title, pages, supersedes=None, amends=None):
    DOCS.append(dict(id=doc_id, split=split, kind=kind, number=number, date=date, title=title, pages=pages,
                     look=LOOKS.get(doc_id, "clean"), supersedes=supersedes, amends=amends))


# How each document reached the office. "forward" is a page sent on by a messaging app: half the size, strong JPEG loss.
LOOKS = {"V02": "scan", "V05": "forward", "V06": "photo", "T01": "scan", "T02": "forward", "T05": "photo", "T06": "photo", "T09": "scan",
         "T10": "forward", "T13": "forward", "T14": "photo", "T15": "scan", "T16": "photo", "T18": "forward", "T20": "forward",
         "T21": "scan", "T22": "scan"}


def q(split, qtype, question, must, pages, lang="en", why=""):
    """must: list of groups; a group is a string or a list of accepted alternatives. [] = not in the corpus."""
    QUESTIONS.append(dict(split=split, type=qtype, lang=lang, question=question,
                          must=[[g] if isinstance(g, str) else list(g) for g in must],
                          pages=[pages] if isinstance(pages, str) else list(pages), why=why))


def h(t): return ("h", t)
def p(t): return ("p", t)
def ul(*t): return ("list", list(t))
def table(widths, rows, caption=""): return ("table", widths, rows, caption)
def bar(title, labels, series, ylabel, show=True): return ("bar", title, labels, series, ylabel, show)
def line(title, labels, series, ylabel, show=True): return ("line", title, labels, series, ylabel, show)
def cols(left, right): return ("cols", left, right)
def stamp(t): return ("stamp", t)
def sign(t): return ("sign", t)


# ------------------------------------------------------------------ development documents

def hostel(year, number, date, fees, last_date, distance, refund, supersedes=None):
    old = f"This circular is issued in supersession of Circular No. {supersedes}." if supersedes else \
        "This circular takes effect from the date of issue."
    r = fees
    return [
        [h(f"Admission to Government Student Hostels, session {year}"),
         p(f"{old} All heads of institutions are asked to display it on the notice board."),
         h("1. Who may apply"),
         p(f"A student admitted to a full-time course in Suryapur district whose home is more than {distance} km from the "
           "institution may apply for a hostel seat. Students of the final year are given preference when seats are short."),
         h("2. How to apply"),
         p(f"The form is submitted at the hostel office with the admission slip and a residence certificate. The last date for "
           f"receiving forms is {last_date}. Forms received later are kept on a waiting list."),
         h("3. Discipline"),
         p("The gate closes at 9.30 pm. A resident who is absent for more than ten days without permission loses the seat.")],
        [h("4. Charges"),
         table([3, 2, 2, 2], [
             ["Item", ("Amount per year (Rs)", 1, 3)],
             ["", "Single room", "Double room", "Dormitory"],
             ["Seat rent", *r[0]], ["Electricity and water", *r[1]], ["Security deposit", *r[2]]],
             "Table 1: Charges by type of room"),
         h("5. Refund"),
         p(f"The security deposit is returned within {refund} days of leaving the hostel. Seat rent is not returned after the "
           "session has begun."),
         stamp("ISSUED"), sign("Hostel Superintendent (Cell H)")],
    ]


doc("V01", "dev", "circular", "HST/11/2025", "2 May 2025", "Admission to Government Student Hostels, 2025-26",
    hostel("2025-26", "HST/11/2025", "2 May 2025", [["7,200", "4,800", "2,400"], ["1,900", "1,500", "1,100"], ["3,000", "2,000", "1,000"]],
           "20 June 2025", 15, 45))
doc("V02", "dev", "circular", "HST/07/2026", "4 May 2026", "Admission to Government Student Hostels, 2026-27",
    hostel("2026-27", "HST/07/2026", "4 May 2026", [["7,800", "5,250", "2,650"], ["2,050", "1,600", "1,200"], ["3,500", "2,500", "1,250"]],
           "26 June 2026", 12, 30, supersedes="HST/11/2025"), supersedes="HST/11/2025")
doc("V03", "dev", "notice", "LIB/03/2026", "12 January 2026", "District Library: membership, timing and fines", [
    [cols([h("Opening hours"), p("The reading hall is open from 8.00 am to 8.00 pm on working days and from 9.00 am to 1.00 pm on "
                                "Sundays. The library is closed on the second Saturday of every month."),
           h("Membership"), p("Any resident of the district aged 12 or above can become a member. The membership card is valid for "
                              "three years. A lost card is replaced on payment of Rs 40.")],
          [h("Borrowing"), p("A member may take home four books at a time for 21 days. A book can be renewed once, for 14 days, if no "
                            "one else has asked for it. Reference books are not lent."),
           h("Fines"), p("The fine for a late book is Rs 2 per day for the first 15 days and Rs 5 per day after that. The fine never "
                         "exceeds the price of the book.")]),
     stamp("PUBLIC NOTICE")],
    [h("Children's corner"),
     p("Children below 12 may use the children's corner with a parent. Story hour is held every Friday at 4.30 pm."),
     h("Digital room"),
     table([3, 2, 3], [["Service", "Charge (Rs)", "Limit"], ["Computer use", "10 per hour", "2 hours a day"],
                       ["Printing, black and white", "3 per page", "50 pages a day"],
                       ["Scanning", "5 per page", "30 pages a day"]], "Charges in the digital room"),
     sign("District Librarian")]])
doc("V04", "dev", "report", "BUS/REP/2025", "15 April 2026", "Student bus pass scheme: yearly report 2025-26", [
    [h("Summary"),
     p("The scheme gives students of classes 9 to 12 a pass for the town bus service. The student pays a quarter of the monthly "
       "fare and the district pays the rest. Passes are issued at four depots."),
     h("Passes issued by depot"),
     bar("Passes issued by depot, 2025-26", ["Main Stand", "Riverside", "Mill Road", "College Gate"],
         {"Passes": [3420, 1860, 2275, 2940]}, "Passes")],
    [h("Demand over the year"),
     line("Applications received each month", ["Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov"],
          {"Applications": [400, 650, 1800, 2600, 1500, 900, 700, 550]}, "Applications", False),
     p("The peak falls just after the schools reopen. Two extra counters were run in that month.")],
    [h("Cost"),
     table([3, 2, 2], [["Head", "2024-25 (Rs lakh)", "2025-26 (Rs lakh)"], ["District share of fares", "61.4", "72.9"],
                       ["Printing of passes", "2.1", "2.6"], ["Counter staff", "8.8", "9.3"], ["Total", "72.3", "84.8"]],
           "Table 2: Expenditure"),
     p("A lost pass is replaced once in a year on payment of Rs 60 and a written statement."),
     sign("Transport Cell")]])
doc("V05", "dev", "scheme", "AGR/21/2026", "9 March 2026", "Improved seed support for small farmers, Kharif 2026", [
    [h("Aim of the scheme"),
     p("The scheme helps farmers who hold not more than 2 hectares to buy certified seed. Support is given for one crop in a season."),
     h("Eligibility"),
     ul("The holding is in Suryapur district and is not more than 2 hectares.",
        "The farmer has not taken seed support in the last two seasons.",
        "Tenant farmers may apply with a letter from the land owner."),
     h("Documents"), p("Land record extract, bank passbook copy and one photograph.")],
    [h("Rate of support"),
     table([2, 2, 2, 2], [["Crop", "Variety group", "Support (% of price)", "Ceiling (Rs per ha)"],
                          [("Paddy", 2, 1), "Short duration", "50", "1,650"], ["Long duration", "40", "1,400"],
                          [("Pulses", 2, 1), "Green gram", "60", "2,150"], ["Pigeon pea", "55", "1,980"],
                          ["Millets", "All", "65", "1,250"]], "Table 1: Support by crop"),
     p("The ceiling applies to each hectare or part of a hectare.")],
    [h("Procedure"),
     p("The farmer buys the seed from a listed dealer, keeps the bill and files the claim at the block farm office within 25 days "
       "of purchase. The amount is paid to the bank account within 40 days of the claim."),
     h("Complaints"), p("A complaint about seed quality is made to the block officer within 10 days of sowing, with the bag label."),
     sign("Farm Support Cell")]])
doc("V06", "dev", "notice", "SKL/05/2026", "18 May 2026", "Short skill courses: admission notice", [
    [h("Courses offered"),
     table([3, 2, 2, 2], [["Course", "Length", "Seats", "Fee (Rs)"], ["Two-wheeler repair", "12 weeks", "40", "900"],
                          ["Tailoring", "16 weeks", "35", "750"], ["Solar panel fitting", "10 weeks", "25", "1,200"],
                          ["Bakery", "8 weeks", "30", "1,050"]], "Courses from July 2026"),
     p("Classes are held at the Training Centre, Mill Road, from Monday to Friday.")],
    [h("Who may join"),
     p("Applicants must be between 18 and 40 years of age and must have passed class 8. For solar panel fitting the minimum is a pass "
       "in class 10."),
     h("Fee waiver"), p("Women applicants and persons with disability pay half of the course fee."),
     h("Dates"), p("Forms are accepted up to 12 June 2026. The list of selected applicants is displayed on 22 June 2026."),
     stamp("RECEIVED"), sign("Skill Cell")]])
doc("V07", "dev", "report", "WQ/02/2026", "20 February 2026", "Drinking water quality in Suryapur town, 2025", [
    [h("Samples tested"),
     p("The laboratory tested 1,264 samples taken from taps and hand pumps. Samples are taken in every ward once in two months."),
     bar("Samples failing the test, by zone", ["North", "South", "East", "West", "Central"],
         {"Failed samples": [18, 41, 27, 12, 33]}, "Samples"),
     p("A failed sample is followed by a second test after the line is flushed.")],
    [h("Residual chlorine"),
     line("Average residual chlorine, mg per litre", ["Jan", "Mar", "May", "Jul", "Sep", "Nov"],
          {"Chlorine": [0.42, 0.38, 0.31, 0.22, 0.29, 0.36]}, "mg/l"),
     p("The target is at least 0.20 mg per litre at the tap."), sign("Water Laboratory")]])

q("dev", "text", "How long is a district library membership card valid?", [["three years", "3 years"]], "V03-1")
q("dev", "text", "Within how many days of buying seed must the farmer file the claim?", ["25"], "V05-3")
q("dev", "text", "What is the minimum schooling needed to join the solar panel fitting course?", [["class 10", "10th"]], "V06-2")
q("dev", "text", "What does it cost to replace a lost student bus pass?", ["60"], "V04-3")
q("dev", "table", "What is the ceiling of seed support per hectare for pigeon pea?", ["1980"], "V05-2")
q("dev", "table", "How many seats does the bakery course have?", ["30"], "V06-1")
q("dev", "table", "What is the charge for scanning a page in the library's digital room?", ["5"], "V03-2")
q("dev", "table", "How much did the district spend on printing bus passes in 2025-26?", ["2.6"], "V04-3")
q("dev", "table", "What percentage of the price is supported for long duration paddy seed?", ["40"], "V05-2")
q("dev", "chart", "Which depot issued the fewest student bus passes in 2025-26?", ["Riverside"], "V04-1")
q("dev", "chart", "In which month did applications for student bus passes peak?", [["Jul", "July"]], "V04-2")
q("dev", "chart", "How many water samples failed the test in the Central zone?", ["33"], "V07-1")
q("dev", "multi", "What is the fee for the tailoring course for a woman applicant?", ["375"], ["V06-1", "V06-2"], why="750 / 2")
q("dev", "multi", "By which date must forms for the two-wheeler repair course be handed in, and how long is the course?",
  ["12 June 2026", "12 weeks"], ["V06-2", "V06-1"])
q("dev", "version", "What is the current yearly seat rent for a double room in the government student hostel?", ["5250"], "V02-2")
q("dev", "version", "What is the last date for hostel forms now in force?", ["26 June 2026"], "V02-1")
q("dev", "version", "Under Circular HST/11/2025, within how many days was the hostel security deposit returned?", ["45"], "V01-2")
q("dev", "table", "ज़िला पुस्तकालय में कंप्यूटर इस्तेमाल करने का शुल्क प्रति घंटा कितना है?", ["10"], "V03-2", lang="hi")
q("dev", "text", "कौशल प्रशिक्षण कोर्स में प्रवेश के लिए आयु सीमा क्या है?", ["18", "40"], "V06-2", lang="hi")
q("dev", "chart", "2025-26 में कॉलेज गेट डिपो से कितने बस पास जारी हुए?", ["2940"], "V04-1", lang="hi")
q("dev", "none", "What is the fee for the beautician course at the Training Centre?", [], [], why="no such course")
q("dev", "none", "How much seed support is given for cotton?", [], [], why="crop not in the table")
q("dev", "none", "What is the monthly mess charge in the government student hostel?", [], [], why="mess never mentioned")
q("dev", "none", "How many arsenic tests failed in Suryapur town in 2025?", [], [], why="arsenic never mentioned")
q("dev", "none", "What is the phone number of the District Librarian?", [], [], why="no phone number printed")


# ------------------------------------------------------------------ test documents

def scholarship(session, limit, marks, rates, last_date, bank_days, renewal, attendance, supersedes=None):
    old = (f"This circular replaces Circular No. {supersedes}, which stands withdrawn from today."
           if supersedes else "This is the first circular under the scheme.")
    return [
        [h(f"Suryodaya Post-Matric Scholarship, session {session}"),
         p(f"{old} It applies to students of recognised colleges, polytechnics and training institutes in the district."),
         h("1. Eligibility"),
         ul(f"The yearly income of the family from all sources is not more than Rs {limit}.",
            f"The student has scored at least {marks} per cent in the last public examination.",
            "The student does not receive another scholarship for the same course.",
            "Not more than two children of a family receive the scholarship at the same time."),
         h("2. Application"),
         p(f"The application is filed through the institution. The institution must forward it by {last_date}. An application sent "
           "directly to this office is returned.")],
        [h("3. Rate of scholarship"),
         table([3, 2, 2, 2], [
             [("Group of courses", 2, 1), ("Monthly maintenance (Rs)", 1, 2), ("Book grant per year (Rs)", 2, 1)],
             ["Hosteller", "Day scholar"],
             ["Group I: degree in medicine or engineering", *rates[0]],
             ["Group II: other degree courses", *rates[1]],
             ["Group III: diploma and certificate courses", *rates[2]],
             ["Group IV: classes 11 and 12", *rates[3]]], "Table 1: Rates for ten months in a year"),
         p("Maintenance is paid for ten months in a year. A student who joins after September receives it from the month of joining.")],
        [h("4. Payment"),
         p(f"The amount is credited to the student's bank account within {bank_days} days of sanction. The account must be in the "
           "name of the student."),
         h("5. Renewal"),
         p(f"The scholarship is renewed each year if the student passes the yearly examination with {renewal} per cent marks and has "
           f"an attendance of {attendance} per cent. A gap of one year is allowed on medical grounds."),
         h("6. Recovery"), p("If a statement in the form is found false, the whole amount is recovered with interest of 10 per cent."),
         stamp("APPROVED"), sign("Scholarship Cell")]]


doc("T01", "test", "circular", "SCH/14/2024", "10 July 2024", "Suryodaya Post-Matric Scholarship 2024-25",
    scholarship("2024-25", "2,00,000", 50, [["1,000", "550", "2,400"], ["700", "400", "1,600"], ["450", "300", "1,100"], ["350", "225", "800"]],
                "30 September 2024", 60, 45, 70))
doc("T02", "test", "circular", "SCH/09/2025", "8 July 2025", "Suryodaya Post-Matric Scholarship 2025-26",
    scholarship("2025-26", "2,50,000", 50, [["1,150", "625", "2,700"], ["800", "450", "1,800"], ["525", "340", "1,250"], ["400", "260", "900"]],
                "15 October 2025", 45, 45, 75, supersedes="SCH/14/2024"), supersedes="SCH/14/2024")
doc("T03", "test", "circular", "SCH/06/2026", "6 July 2026", "Suryodaya Post-Matric Scholarship 2026-27",
    scholarship("2026-27", "3,00,000", 55, [["1,350", "725", "3,100"], ["925", "510", "2,050"], ["610", "385", "1,400"], ["460", "290", "1,050"]],
                "31 October 2026", 30, 50, 75, supersedes="SCH/09/2025"), supersedes="SCH/09/2025")


def fees(rows, copies, urgent, lost, supersedes=None):
    old = (f"The fees in Order No. {supersedes} are cancelled and the fees below apply." if supersedes else
           "The fees below apply at all service counters.")
    return [
        [h("Fees for certificates issued at the service counter"), p(old),
         table([4, 2, 2], [["Certificate", "Fee (Rs)", "Time limit (working days)"], *rows], "Schedule A: Certificates"),
         p("No fee is charged from persons with disability or from holders of a priority ration card.")],
        [h("Certified copies and other services"),
         table([4, 2], [["Service", "Fee (Rs)"], *copies], "Schedule B: Copies"),
         h("Urgent service"),
         p(f"An applicant who needs the certificate within {urgent[0]} working days pays an extra Rs {urgent[1]}. Urgent service is not "
           "available for the solvency certificate."),
         h("Lost receipt"), p(f"A certificate is handed over without the receipt only after an entry in the register and a payment of Rs {lost}."),
         stamp("COUNTER COPY"), sign("Service Counter Cell")]]


doc("T04", "test", "order", "FEE/02/2025", "3 February 2025", "Fees for certificates and copies",
    fees([["Residence certificate", "30", "7"], ["Income certificate", "30", "10"], ["Community certificate", "40", "15"],
          ["Solvency certificate", "250", "21"], ["Legal heir certificate", "120", "30"]],
         [["Copy of a land record, per page", "15"], ["Copy of a map, per sheet", "80"], ["Copy of an order, per page", "10"]],
         ("3", "100"), "20"))
doc("T05", "test", "order", "FEE/01/2026", "19 January 2026", "Fees for certificates and copies (revised)",
    fees([["Residence certificate", "45", "5"], ["Income certificate", "45", "7"], ["Community certificate", "55", "12"],
          ["Solvency certificate", "320", "18"], ["Legal heir certificate", "150", "25"]],
         [["Copy of a land record, per page", "20"], ["Copy of a map, per sheet", "110"], ["Copy of an order, per page", "12"]],
         ("2", "175"), "35", supersedes="FEE/02/2025"), supersedes="FEE/02/2025")
doc("T06", "test", "rules", "HALL/04/2025", "11 August 2025", "Rules for booking the community halls", [
    [h("1. Halls covered by these rules"),
     p("The rules cover the three community halls run by the office: Ashoka Hall, Lotus Hall and Banyan Hall."),
     h("2. Booking"),
     p("A hall is booked at the counter not earlier than 90 days and not later than 7 days before the event. A booking is confirmed "
       "only when the full rent and the deposit are paid. One person may hold only one confirmed booking at a time."),
     h("3. Hours"), p("The halls are used between 7.00 am and 10.30 pm. Loudspeakers must be switched off by 10.00 pm.")],
    [h("4. Rent"),
     table([2, 2, 2, 2, 2], [
         [("Hall", 2, 1), ("Capacity (persons)", 2, 1), ("Rent per day (Rs)", 1, 2), ("Deposit (Rs)", 2, 1)],
         ["Weekday", "Weekend or holiday"],
         ["Ashoka Hall", "450", "9,000", "12,500", "5,000"],
         ["Lotus Hall", "250", "5,500", "7,800", "3,000"],
         ["Banyan Hall", "120", "2,800", "3,900", "1,500"]], "Table 1: Rent and deposit"),
     p("Registered self-help groups pay 60 per cent of the rent on weekdays.")],
    [h("5. Cancellation"),
     table([4, 3], [["Notice given before the event", "Part of the rent returned"], ["30 days or more", "90 per cent"],
                    ["15 to 29 days", "50 per cent"], ["Less than 15 days", "Nothing"]], "Table 2: Refund on cancellation"),
     h("6. Damage"), p("The cost of damage is taken from the deposit. The balance is returned within 12 working days."),
     h("7. Cleaning"), p("The hall is handed back clean by 9.00 am on the next day. Otherwise a cleaning charge of Rs 1,100 is taken."),
     sign("Estate Cell")]])
doc("T07", "test", "corrigendum", "HALL/04/2025-C1", "5 March 2026", "Corrigendum to the rules for booking the community halls", [
    [h("Corrigendum No. 1"),
     p("In the rules for booking the community halls, No. HALL/04/2025 dated 11 August 2025, the following changes are made. All other "
       "rules stay as they are."),
     ul("In rule 2, for the words 'not earlier than 90 days', read 'not earlier than 120 days'.",
        "In rule 3, for the time '10.00 pm' for loudspeakers, read '9.30 pm'.",
        "In rule 7, for the cleaning charge of 'Rs 1,100', read 'Rs 1,600'."),
     p("The changes apply to events held on or after 1 April 2026."), stamp("CORRIGENDUM"), sign("Estate Cell")]],
    amends="HALL/04/2025")


def water(rates, conn, late, meter, supersedes=None):
    old = f"Order No. {supersedes} ceases to have effect." if supersedes else "This order applies to all town connections."
    return [
        [h("Water charges for town connections"), p(old),
         table([3, 2, 2, 2], [["Monthly use (kilolitres)", "Home (Rs per kl)", "Shop (Rs per kl)", "Factory (Rs per kl)"], *rates],
               "Table 1: Charge by slab"),
         p("The charge for each slab applies only to the water used within that slab.")],
        [h("New connection"),
         table([3, 2, 2], [["Pipe size", "Connection fee (Rs)", "Road repair (Rs)"], *conn], "Table 2: New connections"),
         h("Late payment"),
         p(f"A bill is payable within 21 days. After that a surcharge of {late} per cent a month is added. Supply may be cut after three "
           "unpaid bills."),
         h("Meters"), p(f"Testing a meter at the request of the consumer costs Rs {meter}. The amount is returned if the meter is found faulty."),
         sign("Water Supply Cell")]]


doc("T08", "test", "order", "WTR/08/2025", "25 March 2025", "Water charges for town connections",
    water([["Up to 10", "6.50", "18.00", "32.00"], ["11 to 20", "9.00", "24.00", "38.00"], ["Above 20", "14.00", "31.00", "46.00"]],
          [["15 mm", "1,400", "600"], ["20 mm", "2,100", "750"], ["25 mm", "3,300", "900"]], "1.5", "200"))
doc("T09", "test", "order", "WTR/05/2026", "27 March 2026", "Water charges for town connections (2026)",
    water([["Up to 10", "7.25", "20.50", "35.00"], ["11 to 20", "10.50", "27.00", "42.50"], ["Above 20", "16.75", "35.00", "51.00"]],
          [["15 mm", "1,650", "700"], ["20 mm", "2,450", "850"], ["25 mm", "3,800", "1,050"]], "2", "260", supersedes="WTR/08/2025"),
    supersedes="WTR/08/2025")
doc("T10", "test", "norms", "REL/17/2025", "14 September 2025", "Relief for crop loss, livestock and houses", [
    [h("When relief is paid"),
     p("Relief is paid after flood, hailstorm, drought or fire when the loss is found by the joint inspection team. For crops the loss "
       "must be 33 per cent or more of the expected yield. The team visits within 10 days of the report."),
     h("How to report a loss"),
     p("The farmer reports the loss to the village officer within 72 hours. A report by telephone must be confirmed in writing."),
     h("Upper limit"), p("Relief for crops is limited to 2 hectares for each farmer.")],
    [h("Rates"),
     table([2, 3, 3], [["Head", "Kind of loss", "Relief (Rs)"],
                       [("Crops, per hectare", 3, 1), "Rain-fed crop", "8,500"], ["Irrigated crop", "17,000"], ["Orchard or perennial crop", "22,500"],
                       [("Livestock, per animal", 3, 1), "Cow or buffalo", "37,500"], ["Goat or sheep", "4,000"], ["Bullock", "32,000"],
                       [("Houses, per house", 2, 1), "Fully damaged", "1,20,000"], ["Partly damaged", "6,500"]], "Table 1: Rates of relief"),
     p("Poultry is paid at Rs 100 a bird, up to 50 birds.")],
    [h("Payment and appeal"),
     p("The amount is paid within 30 days of the inspection report. A person who does not agree with the assessment may appeal to the "
       "Additional Collector within 15 days. The decision on the appeal is final."),
     h("Papers needed"), ul("Report of loss with the date and the survey number", "Land record extract or tenancy paper", "Bank account details",
                            "For livestock, a certificate of the veterinary officer"), sign("Relief Cell")]])
doc("T11", "test", "notice", "VND/06/2026", "22 April 2026", "Street vendors: registration and vending places", [
    [cols([h("Registration"), p("Every person who sells goods from a cart, stall or basket must be registered. A certificate of vending is "
                               "given for five years. The registration fee is Rs 150 for a moving vendor and Rs 400 for a fixed stall."),
           h("Size of stall"), p("A fixed stall may not be larger than 6 feet by 4 feet. A roof may project by one foot.")],
          [h("No-vending zones"), p("Vending is not allowed within 100 metres of a hospital gate, on bridges and in front of fire hydrants. In "
                                    "the Clock Tower market vending is allowed only from 5.00 pm to 10.00 pm."),
           h("Transfer"), p("The certificate cannot be sold. After the death of the holder it passes to the spouse or a dependent child on "
                            "application within 90 days.")]), stamp("NOTICE")],
    [h("Monthly charge for a vending place"),
     table([3, 2, 2, 2], [["Place", "Moving cart (Rs)", "Fixed stall (Rs)", "Places available"], ["Clock Tower market", "240", "680", "85"],
                          ["Bus stand road", "210", "590", "60"], ["Temple street", "160", "430", "110"], ["River front", "130", "350", "45"]],
           "Monthly charges"),
     p("The charge is waived for the month of August. A vendor who does not pay for three months loses the place."), sign("Market Cell")]])
doc("T12", "test", "report", "REP/ANN/2025", "30 June 2026", "Yearly report of the citizen service counters, 2025-26", [
    [h("The year in brief"),
     p("The office runs nine service counters in the district. In the year 2025-26 they received 1,48,300 applications and closed "
       "1,41,900 of them. The number of staff at the counters rose from 62 to 71."),
     p("Two mobile vans were added in November 2025 for villages more than 25 km from a counter.")],
    [h("Applications by service"),
     bar("Applications received by service, 2025-26 (thousand)", ["Income", "Residence", "Community", "Land copy", "Pension", "Other"],
         {"Applications": [41.2, 33.6, 21.5, 27.4, 14.8, 9.8]}, "Thousand"),
     p("Requests for certificates make up most of the work of the counters.")],
    [h("Time taken"),
     line("Average days to issue a certificate", ["Q1", "Q2", "Q3", "Q4"], {"Town counters": [8.4, 7.9, 6.2, 5.1], "Village counters": [12.6, 11.8, 10.3, 9.4]},
          "Days"),
     p("The fall in the second half followed the move to one single register.")],
    [h("Complaints"),
     bar("Complaints received, by cause", ["Delay", "Wrong entry", "Behaviour", "Fee dispute", "System down"], {"Complaints": [310, 180, 60, 90, 240]},
         "Complaints", False),
     p("Every complaint is answered in writing. The average time for an answer was 11 days.")],
    [h("Income and expenditure"),
     table([3, 2, 2, 2], [["Head", "2023-24 (Rs lakh)", "2024-25 (Rs lakh)", "2025-26 (Rs lakh)"], ["Fees collected", "38.6", "44.1", "58.7"],
                          ["Salaries", "212.4", "229.8", "251.3"], ["Mobile vans", "0", "0", "31.5"], ["Rent and power", "26.9", "28.2", "29.6"]],
           "Table 3: Accounts of the counters"), sign("Reports Cell")]])
doc("T13", "test", "instructions", "EXM/12/2026", "2 March 2026", "Clerk recruitment test 2026: instructions and timetable", [
    [h("For candidates"),
     ul("Reach the centre 60 minutes before the paper. The gate closes 15 minutes before the paper.",
        "Bring the admit card and one photo identity document in original.",
        "Mobile phones, smart watches and calculators are not allowed.",
        "A candidate may leave the hall only after half of the time has passed."),
     h("Help for candidates with disability"),
     p("A candidate who cannot write gets a scribe and 20 minutes of extra time for every hour. The request is made by 20 March 2026.")],
    [h("Timetable"),
     table([2, 3, 2, 2, 2], [["Date", "Paper", "Start", "Length", "Marks"],
                             [("11 April 2026", 2, 1), "General knowledge", "10.00 am", "90 minutes", "100"], ["Arithmetic", "2.00 pm", "75 minutes", "75"],
                             [("12 April 2026", 2, 1), "English", "10.00 am", "60 minutes", "50"], ["Hindi", "2.30 pm", "60 minutes", "50"],
                             ["18 April 2026", "Typing test", "9.30 am", "20 minutes", "25"]], "Table 1: Papers"),
     p("The typing test is held only for candidates who qualify in the four written papers.")],
    [h("Marks and result"),
     p("A quarter of a mark is taken away for each wrong answer in general knowledge and arithmetic. There is no such cut in the language "
       "papers. A candidate must score 40 per cent in every paper."),
     p("The answer key is shown on 21 April 2026. An objection costs Rs 75 for each question and is filed within 4 days. The result is "
       "published on 22 May 2026."), sign("Examination Cell")]])
doc("T14", "test", "notice", "FSH/03/2026", "28 May 2026", "Fishing licence for Suryapur reservoir, 2026-27", [
    [h("Licence fee"),
     table([3, 2, 2, 2], [["Kind of gear", "Resident (Rs)", "Non-resident (Rs)", "Daily limit (kg)"], ["Rod and line", "120", "300", "5"],
                          ["Cast net", "350", "800", "20"], ["Gill net", "900", "2,200", "45"], ["Boat with net", "1,750", "4,100", "80"]],
           "Licence fee by gear"),
     p("The licence runs from 1 September to 31 May. Fishing co-operatives pay 70 per cent of the resident fee.")],
    [h("Closed season"), p("No fishing is allowed from 1 June to 31 August, when the fish breed. During this time the boats are kept at the "
                          "north jetty."),
     h("Size of mesh"), p("A net with a mesh smaller than 40 mm may not be used. Fish of less than 250 grams must be put back."),
     h("Penalty"), p("Fishing without a licence is punished with a fine of Rs 2,500 for the first time and Rs 6,000 after that. The catch is "
                    "sold and the money goes to the reservoir fund."), stamp("VALID 2026-27"), sign("Fisheries Cell")]])
doc("T15", "test", "scheme", "SOL/10/2026", "15 June 2026", "Rooftop solar support for homes", [
    [h("What the scheme offers"),
     p("The district adds its own support to homes that put a solar plant on the roof. The plant must be connected to the grid through a "
       "two-way meter. Rented homes are covered if the owner agrees in writing."),
     h("Who can apply"), ul("The home has a working electricity connection in the name of the applicant.", "The roof has at least 10 square metres "
                            "of free space for each kilowatt.", "No other district support was taken for solar water heating.")],
    [h("Support by size of plant"),
     table([2, 2, 2, 2], [["Size (kW)", "District support (Rs)", "Loan interest (% a year)", "Units a month (about)"], ["1", "12,000", "6.0", "110"],
                          ["2", "22,000", "6.5", "220"], ["3", "30,000", "7.0", "330"], ["4 to 5", "34,000", "7.5", "440 to 550"]], "Table 1: Support"),
     p("Homes headed by a widow receive 15 per cent more than the support shown in the table.")],
    [h("Steps"),
     ul("Step 1: the applicant registers at the energy desk and pays Rs 250, which is not returned.",
        "Step 2: the roof is checked within 14 days.", "Step 3: a listed company fits the plant within 60 days of approval.",
        "Step 4: the two-way meter is fitted and the plant is inspected.", "Step 5: the support is paid within 21 days of the inspection."),
     h("Care of the plant"), p("The company repairs the plant free of charge for five years. The panels are cleaned every two weeks by the owner."),
     sign("Energy Desk")]])
doc("T16", "test", "rules", "TRV/01/2026", "7 January 2026", "Travel and daily allowance for office staff", [
    [h("1. General"),
     p("The rules apply to all staff who travel on duty beyond 8 km from their place of work. Travel must be approved before it begins. A "
       "claim is filed within 60 days of the end of the journey, otherwise it lapses."),
     h("2. Advance"), p("Up to 80 per cent of the expected cost may be drawn as an advance. The advance is settled within 15 days of return.")],
    [h("3. Daily allowance and hotel limit"),
     table([2, 2, 2, 2, 2], [[("Pay level", 2, 1), ("Daily allowance (Rs)", 1, 2), ("Hotel limit per night (Rs)", 1, 2)],
                             ["Capital city", "Other places", "Capital city", "Other places"],
                             ["Level 1 to 4", "500", "380", "900", "650"], ["Level 5 to 8", "750", "560", "1,800", "1,200"],
                             ["Level 9 and above", "1,000", "780", "3,200", "2,300"]], "Table 1: Limits by pay level"),
     p("For an absence of 6 to 12 hours, 70 per cent of the daily allowance is paid. Below 6 hours, 30 per cent is paid.")],
    [h("4. Mode of travel"),
     table([2, 3, 3], [["Pay level", "Train", "Road"], ["Level 1 to 4", "Sleeper class", "Ordinary bus"], ["Level 5 to 8", "AC three tier", "AC bus"],
                       ["Level 9 and above", "AC two tier", "Taxi, at Rs 16 per km"]], "Table 2: Entitlement"),
     h("5. Own vehicle"), p("Staff who use their own motor cycle are paid Rs 7.50 per km, and Rs 14 per km for a car. Toll is paid against the receipt."),
     sign("Accounts Cell")]])
doc("T17", "test", "circular", "GEN/40/2025", "10 December 2025", "Office holidays and working hours in 2026", [
    [h("Office hours"),
     p("The office works from 9.45 am to 6.00 pm from Monday to Friday, with a lunch break from 1.15 pm to 1.45 pm. The public counters take "
       "applications until 4.30 pm."),
     h("Restricted holidays"), p("Each member of staff may choose three days from the list of restricted holidays. The choice is made by 15 January 2026.")],
    [h("Closed days for local events"),
     table([3, 2, 2], [["Event", "Date", "Offices closed"], ["District foundation day", "17 February 2026", "All"], ["River fair", "23 March 2026", "Town offices only"],
                       ["Harvest week, first day", "19 October 2026", "All"], ["Orchard festival", "7 May 2026", "Block offices only"]], "Local closed days"),
     p("If work on a closed day cannot be avoided, a day off is given within 30 days."), sign("General Section")]])
doc("T18", "test", "notice", "WST/09/2026", "1 June 2026", "House-to-house waste collection: charges and days", [
    [h("Collection days"),
     table([2, 3, 3], [["Ward group", "Wet waste", "Dry waste"], ["Wards 1 to 8", "Every day", "Tuesday and Saturday"],
                       ["Wards 9 to 15", "Every day", "Monday and Thursday"], ["Wards 16 to 24", "Every day except Sunday", "Wednesday"]], "Table 1: Days"),
     p("The vehicle comes between 6.30 am and 10.30 am. Waste is handed over in two separate bins.")],
    [h("Monthly charge"),
     table([4, 2], [["Kind of place", "Charge (Rs)"], ["House up to 50 square metres", "30"], ["House above 50 square metres", "60"], ["Shop or office", "140"],
                    ["Hotel or restaurant", "750"], ["Wedding hall, per event", "1,900"]], "Table 2: Charges"),
     p("Mixed waste is not taken. After two warnings a fine of Rs 200 is charged. A household that makes its own compost pays half."),
     sign("Sanitation Cell")]])
doc("T19", "test", "procedure", "TRE/02/2026", "16 January 2026", "Permission to fell or prune trees on private land", [
    [cols([h("When permission is needed"), p("Permission is needed to fell any tree with a girth of more than 50 cm, measured at chest height. "
                                           "Eucalyptus, subabul and casuarina grown on farms are exempt."),
           h("Application"), p("The owner applies with a sketch of the land and a photograph of each tree. The fee is Rs 75 for each tree. "
                               "An inspector visits within 12 days.")],
          [h("Planting in return"), p("For every tree felled the owner plants three saplings within 60 days and looks after them for three years. If "
                                      "there is no space, Rs 850 is paid for each sapling not planted."),
           h("Danger"), p("A tree that is about to fall may be cut at once. The owner informs the office within 24 hours and keeps photographs.")])],
    [h("Penalty"), p("Felling without permission is punished with a fine of Rs 5,000 for each tree. The timber is taken over by the office."),
     h("Validity"), p("A permission is valid for 45 days. It can be extended once by 30 days."),
     h("Pruning"), p("Branches of less than 15 cm girth may be pruned without permission between November and February."), stamp("GREEN CELL"),
     sign("Tree Officer")]])
doc("T20", "test", "report", "SPT/REP/2025", "12 May 2026", "Sports coaching centres: figures for 2025-26", [
    [h("Trainees by sport"),
     bar("Trainees by sport, 2025-26", ["Football", "Hockey", "Athletics", "Kabaddi", "Archery"], {"Boys": [220, 160, 185, 140, 45], "Girls": [95, 130, 170, 110, 60]},
         "Trainees"),
     p("Coaching is free. Trainees must attend at least four days a week.")],
    [h("Medals at state level"),
     line("State level medals won", ["2020-21", "2021-22", "2022-23", "2023-24", "2024-25", "2025-26"], {"Medals": [6, 11, 9, 17, 22, 28]}, "Medals"),
     p("A state medal brings a yearly stipend of Rs 12,000 and a national medal Rs 30,000."), sign("Sports Cell")]])
doc("T21", "test", "tender", "TND/18/2026", "24 July 2026", "Notice inviting bids: furniture for reading rooms", [
    [h("Scope"),
     p("Sealed bids are invited for the supply of furniture to 26 village reading rooms. The estimated cost is Rs 18.40 lakh. The supply is "
       "completed within 75 days of the order."),
     h("Dates"),
     table([4, 3], [["Event", "Date and time"], ["Sale of bid papers begins", "27 July 2026"], ["Meeting before the bid", "5 August 2026, 11.00 am"],
                    ["Last time for bids", "19 August 2026, 3.00 pm"], ["Opening of technical bids", "20 August 2026, 11.30 am"]], "Dates")],
    [h("Items"),
     table([3, 2, 4], [["Item", "Quantity", "Main requirement"], ["Reading table", "104", "Steel frame, top of 18 mm board"], ["Chair without arms", "624", "Steel tube, load of 120 kg"],
                       ["Book rack", "130", "Five shelves, powder coated"], ["Notice board", "26", "4 feet by 3 feet, aluminium frame"]], "Schedule of items"),
     p("A sample of each item is shown to the committee before supply.")],
    [h("Conditions for bidders"),
     ul("Earnest money of Rs 36,800 is deposited with the bid. Registered small units are exempt.", "The bidder has completed similar work of at least Rs 7 lakh in one of the last three years.",
        "The price of the bid paper is Rs 1,180.", "The bid stays valid for 120 days."),
     h("Delay"), p("For delay, half a per cent of the value of the pending goods is cut for each week, up to 10 per cent."),
     h("Guarantee"), p("The furniture carries a guarantee of 24 months. Five per cent of the bill is held until then."), sign("Purchase Cell")]])
doc("T22", "test", "order", "RD/13/2025", "18 November 2025", "Cutting of roads for pipes and cables: charges for repair", [
    [h("Permission"),
     p("No road is cut without permission. The application is filed 15 days before the work with a plan of the route. No road may be cut between "
       "15 June and 30 September, except to repair a leak."),
     h("Working rules"), p("The cut is fenced and lit at night. A trench longer than 100 metres is opened in parts."),
     h("New roads"), p("A road laid less than three years ago is cut only with the approval of the Chief Engineer, and the charge is doubled.")],
    [h("Repair charge"),
     table([3, 2, 2], [["Surface", "Charge (Rs per sq m)", "Guarantee deposit (Rs per sq m)"], ["Concrete", "4,150", "830"], ["Asphalt", "2,700", "540"],
                       ["Paver blocks", "1,350", "270"], ["Gravel", "480", "95"]], "Table 1: Charges by surface"),
     p("The guarantee deposit is returned after 12 months if the repaired part has not sunk."), stamp("ROADS"), sign("Roads Cell")]])

# ------------------------------------------------------------------ test questions
T = "test"
# text (16, of which 3 Hindi)
q(T, "text", "How close to a hospital entrance may a street vendor sell?", ["100"], "T11-1")
q(T, "text", "For how many years is a vending certificate given?", [["five", "5"]], "T11-1")
q(T, "text", "How soon must a farmer inform the village officer about crop damage?", ["72"], "T10-1")
q(T, "text", "To whom can one appeal if the relief assessment seems wrong?", ["Additional Collector"], "T10-3")
q(T, "text", "What trunk size makes tree felling subject to permission?", ["50"], "T19-1")
q(T, "text", "How many saplings must be planted for one felled tree?", [["three", "3"]], "T19-1")
q(T, "text", "What is the smallest net mesh allowed in the reservoir?", ["40"], "T14-2")
q(T, "text", "What do staff get per kilometre when they go on duty by their own motor cycle?", ["7.50"], "T16-3")
q(T, "text", "How much of the expected travel cost can staff draw in advance?", ["80"], "T16-1")
q(T, "text", "During which months is road cutting banned?", ["15 June", "30 September"], "T22-1")
q(T, "text", "What does an objection to the answer key of the clerk test cost?", ["75"], "T13-3")
q(T, "text", "How long does the company repair a rooftop solar plant for free?", [["five", "5"]], "T15-3")
q(T, "text", "How much earnest money goes with a bid for reading room furniture?", ["36800"], "T21-3")
q(T, "text", "सार्वजनिक काउंटर पर आवेदन कितने बजे तक लिए जाते हैं?", ["4.30"], "T17-1", lang="hi")
q(T, "text", "बिना लाइसेंस के पहली बार मछली पकड़ने पर कितना जुर्माना है?", ["2500"], "T14-2", lang="hi")
q(T, "text", "क्लर्क भर्ती परीक्षा में मोबाइल फोन ले जाने की अनुमति है क्या?", [["not allowed", "no", "नहीं", "not permitted"]], "T13-1", lang="hi")
# table (20, of which 4 Hindi)
q(T, "table", "What relief is paid for the death of a bullock?", ["32000"], "T10-2")
q(T, "table", "How much does the district pay when a house is partly damaged by flood?", ["6500"], "T10-2")
q(T, "table", "What is the monthly charge for a fixed stall on Temple street?", ["430"], "T11-2")
q(T, "table", "How many vending places are there on the river front?", ["45"], "T11-2")
q(T, "table", "What does a non-resident pay for a gill net licence?", ["2200"], "T14-1")
q(T, "table", "How many kilograms a day may be caught with a cast net?", ["20"], "T14-1")
q(T, "table", "What is the hotel limit per night outside the capital for staff of level 5 to 8?", ["1200"], "T16-2")
q(T, "table", "Which class of train may staff at pay level 3 use?", ["Sleeper"], "T16-3")
q(T, "table", "What is the length of the arithmetic paper?", ["75"], "T13-2")
q(T, "table", "At what time does the Hindi paper of the clerk test start?", ["2.30"], "T13-2")
q(T, "table", "What is the district support for a 3 kW solar plant?", ["30000"], "T15-2")
q(T, "table", "On which days is dry waste collected in ward 12?", ["Monday", "Thursday"], "T18-1")
q(T, "table", "What repair charge per square metre applies to a paver block road?", ["1350"], "T22-2")
q(T, "table", "How many book racks are to be supplied to the reading rooms?", ["130"], "T21-2")
q(T, "table", "How many people fit in Banyan Hall?", ["120"], "T06-2")
q(T, "table", "What did the service counters spend on salaries in 2024-25?", ["229.8"], "T12-5")
q(T, "table", "होटल या रेस्तरां के लिए कचरा उठाने का मासिक शुल्क कितना है?", ["750"], "T18-2", lang="hi")
q(T, "table", "भैंस की मृत्यु पर कितनी राहत राशि मिलती है?", ["37500"], "T10-2", lang="hi")
q(T, "table", "नदी मेला 2026 में किस तारीख को है?", [["23 March 2026", "23 मार्च 2026"]], "T17-2", lang="hi")
q(T, "table", "2 किलोवाट के सोलर प्लांट के लिए ऋण पर ब्याज दर क्या है?", ["6.5"], "T15-2", lang="hi")
# chart (12, of which 2 Hindi)
q(T, "chart", "Which service got the most applications at the counters in 2025-26?", ["Income"], "T12-2")
q(T, "chart", "How many thousand pension applications came to the service counters in 2025-26?", ["14.8"], "T12-2")
q(T, "chart", "What was the average number of days to issue a certificate at village counters in the third quarter?", ["10.3"], "T12-3")
q(T, "chart", "How many days did town counters need on average in Q4 to issue a certificate?", ["5.1"], "T12-3")
q(T, "chart", "What was the second most common cause of complaints at the counters?", ["System down"], "T12-4")
q(T, "chart", "Which cause led to the smallest number of complaints at the service counters?", [["Behaviour", "Behavior"]], "T12-4")
q(T, "chart", "In which sport do girls outnumber boys at the coaching centres?", ["Archery"], "T20-1")
q(T, "chart", "How many girls trained in athletics in 2025-26?", ["170"], "T20-1")
q(T, "chart", "How many state medals were won in 2023-24?", ["17"], "T20-2")
q(T, "chart", "In which year did the number of state medals fall compared with the year before?", [["2022-23", "2022-2023"]], "T20-2")
q(T, "chart", "2025-26 में कितने लड़कों ने कबड्डी का प्रशिक्षण लिया?", ["140"], "T20-1", lang="hi")
q(T, "chart", "2025-26 में राज्य स्तर पर कितने पदक जीते गए?", ["28"], "T20-2", lang="hi")
# multi-page (10)
q(T, "multi", "What does a registered self-help group pay for Lotus Hall on a weekday, and by when must a hall be handed back clean?",
  ["3300", ["9.00", "9 am", "9:00"]], ["T06-2", "T06-3"], why="60% of 5,500")
q(T, "multi", "How much would a widow who heads her home get for a 1 kW solar plant, and within how many days of inspection is it paid?",
  ["13800", "21"], ["T15-2", "T15-3"], why="12,000 x 1.15")
q(T, "multi", "When is the clerk typing test held and when is the result published?", ["18 April", "22 May"], ["T13-2", "T13-3"])
q(T, "multi", "How much relief can a farmer get at most for irrigated crops, given the land limit?", ["34000"], ["T10-1", "T10-2"], why="17,000 x 2")
q(T, "multi", "What is the repair charge per square metre for an asphalt road that was laid last year?", ["5400"], ["T22-1", "T22-2"], why="2,700 x 2")
q(T, "multi", "How many reading tables are to be supplied, and what guarantee must the furniture carry?", ["104", "24"], ["T21-2", "T21-3"])
q(T, "multi", "What is the registration fee for a fixed stall and the monthly charge for one at the Clock Tower market?", ["400", "680"], ["T11-1", "T11-2"])
q(T, "multi", "What does a resident pay for a boat with net, and during which months is fishing closed?", ["1750", ["1 June", "June"], ["31 August", "August"]],
  ["T14-1", "T14-2"])
q(T, "multi", "What is the deadline for staff to file a travel claim, and what is the daily allowance in the capital for level 9?", ["60", "1000"],
  ["T16-1", "T16-2"])
q(T, "multi", "How many applications did the counters receive in 2025-26 and how much was collected in fees that year?", ["148300", "58.7"],
  ["T12-1", "T12-5"])
# version (12)
q(T, "version", "What is the family income limit for the Suryodaya scholarship at present?", ["300000"], "T03-1")
q(T, "version", "What is the monthly maintenance for a day scholar in classes 11 and 12 under the scholarship now in force?", ["290"], "T03-2")
q(T, "version", "By what date must institutions forward Suryodaya scholarship applications this session (2026-27)?", ["31 October 2026"], "T03-1")
q(T, "version", "What book grant did a Group I student receive under Circular SCH/09/2025?", ["2700"], "T02-2")
q(T, "version", "What attendance was needed to renew the scholarship under Circular SCH/14/2024?", ["70"], "T01-3")
q(T, "version", "What is the present fee for an income certificate?", ["45"], "T05-1")
q(T, "version", "How much extra is now charged for urgent issue of a certificate?", ["175"], "T05-2")
q(T, "version", "What was the fee for a legal heir certificate under Order FEE/02/2025?", ["120"], "T04-1")
q(T, "version", "How early can a community hall be booked for an event in June 2026?", ["120"], "T07-1")
q(T, "version", "What cleaning charge applies now if a community hall is not handed back clean?", ["1600"], "T07-1")
q(T, "version", "What does a home pay per kilolitre at present for water use above 20 kilolitres?", ["16.75"], "T09-1")
q(T, "version", "What monthly surcharge is now added to an unpaid water bill?", ["2"], "T09-2")
# more Hindi
q(T, "version", "सूर्योदय छात्रवृत्ति के लिए अभी न्यूनतम अंक कितने प्रतिशत चाहिए?", ["55"], "T03-1", lang="hi")
q(T, "version", "अभी निवास प्रमाण पत्र की फीस कितनी है?", ["45"], "T05-1", lang="hi")
q(T, "table", "अशोका हॉल का सप्ताहांत का किराया कितना है?", ["12500"], "T06-2", lang="hi")
q(T, "text", "पेड़ काटने की अनुमति कितने दिन तक मान्य रहती है?", ["45"], "T19-2", lang="hi")
q(T, "table", "15 mm पाइप के नए पानी के कनेक्शन की फीस अभी कितनी है?", ["1650"], "T09-2", lang="hi")
q(T, "text", "यात्रा भत्ते का दावा कितने दिनों के अंदर करना होता है?", ["60"], "T16-1", lang="hi")
q(T, "text", "घर का मालिक सोलर पैनल कितने समय में एक बार साफ करता है?", [["two weeks", "2 weeks", "दो सप्ताह", "2 सप्ताह", "दो हफ्ते", "दो हफ़्ते", "14"]], "T15-3", lang="hi")
q(T, "table", "कंक्रीट सड़क काटने पर मरम्मत शुल्क प्रति वर्ग मीटर कितना है?", ["4150"], "T22-2", lang="hi")
q(T, "table", "टाइपिंग टेस्ट कितने अंक का है?", ["25"], "T13-2", lang="hi")
q(T, "table", "बस स्टैंड रोड पर चलती ठेली का मासिक शुल्क कितना है?", ["210"], "T11-2", lang="hi")
# not in the corpus (20, of which 3 Hindi): near misses, not other topics
q(T, "none", "What is the fee for a birth certificate at the service counter?", [], [], why="certificate not in Schedule A")
q(T, "none", "How much relief is paid for the loss of a camel?", [], [], why="animal not in the table")
q(T, "none", "What is the monthly charge for a fixed stall at the railway station?", [], [], why="place not in the table")
q(T, "none", "What is the licence fee for fishing with explosives?", [], [], why="gear not in the table")
q(T, "none", "What support does the district give for a 10 kW rooftop solar plant?", [], [], why="table ends at 5 kW")
q(T, "none", "What is the rent of Mango Hall on a weekday?", [], [], why="no such hall")
q(T, "none", "On which date is the interview for the clerk recruitment held?", [], [], why="no interview mentioned")
q(T, "none", "How much do staff get per kilometre for using their own bicycle?", [], [], why="only motor cycle and car")
q(T, "none", "How many trainees took up swimming in 2025-26?", [], [], why="sport not in the chart")
q(T, "none", "How many state medals were won in 2018-19?", [], [], why="chart starts in 2020-21")
q(T, "none", "What is the scholarship for students of doctoral research?", [], [], why="group not in the table")
q(T, "none", "What is the water charge for schools?", [], [], why="only home, shop, factory")
q(T, "none", "Which company won the bid for the reading room furniture?", [], [], why="the notice only invites bids")
q(T, "none", "What is the charge for repairing a cut in a cobblestone road?", [], [], why="surface not in the table")
q(T, "none", "How much does the office charge for collecting electronic waste?", [], [], why="never mentioned")
q(T, "none", "What is the name of the Tree Officer?", [], [], why="only the title is printed")
q(T, "none", "What is the income limit to get relief for a damaged house?", [], [], why="no income limit there")
q(T, "none", "पासपोर्ट सत्यापन की फीस कितनी है?", [], [], lang="hi", why="never mentioned")
q(T, "none", "लोटस हॉल में खाने का शुल्क प्रति व्यक्ति कितना है?", [], [], lang="hi", why="catering never mentioned")
q(T, "none", "पेड़ काटने वाले मज़दूर की रोज़ की मज़दूरी कितनी है?", [], [], lang="hi", why="never mentioned")
