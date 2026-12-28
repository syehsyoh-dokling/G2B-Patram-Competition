# G2B: Verify Prior to Pay

**A goods truck normally sets out with three papers: the invoice, the e-way bill and the lorry receipt. They are checked by hand, by one person after another, in different places. We designed G2B (powered by Patram 1.5) as an AI assistant that reads all three together. It then turns to fixed rules, which match and compare the papers and draw the conclusion. Everything clear and clean is approved automatically, and whatever is in doubt is held until a person decides.**

**Who it is for:** companies that buy or move goods: factories, wholesalers, warehouses, transport companies and similar businesses, each alone or several in one group. G2B is more than a record of purchases and stock. It accompanies the whole process: checking, approval, payment by online transfer (so far in a test bank) and bookkeeping in the formats needed, such as profit and loss, loan application and tax invoice.

**How it works, in short**

1. **Before the truck leaves,** the owner, an authorised clerk or the driver sends the three papers by email, as many do already, or photographs or uploads them in the mobile app (APK). If a company has no such address yet, it chooses one and sets it up in G2B once.
2. **Patram 1.5 reads the papers and the rules check them.** Everybody registered in G2B learns the result, by email or in the mobile app (APK): truck owner, driver, gate guard, purchase desk and others as needed.
3. **At the gate the guard expects the truck,** because the message came first. When it drives in, the gate camera takes its picture and G2B stores it. A recording of the CCTV at the guard post can be loaded as well, as evidence that this truck arrived. G2B takes the pictures from a folder you choose, also one that a cloud drive fills, within seconds after they arrive there, or straight from a live camera.
4. **Everybody works from the same record:** is this really what we ordered, are its papers right, have the goods arrived, are they checked, and are they paid?

Suppliers, truck owners and drivers need no program of their own. They send the papers and get the go-ahead by email. If the same company also runs trucks or sells goods, it can bill its own customers in G2B; each part has its own account, and all of them share one journal.

From the truck's papers to the payment, one unique ID follows the purchase through all four tracks of the Patram Innovision Hackathon (BharatGen). This gives the company one trail it can check, a basis of good corporate governance. The same journal gives a profit and loss statement, the statements a bank asks for with a loan, and the figures for the tax returns, each drafted after the [Indian rule or form it belongs to](DETAILS.md#the-indian-rules-behind-the-papers-and-reports).

![Patram reads three papers, rules check them, and the answer is GO, HOLD or PERSON](docs/flow.png)

## Results at a glance: the Playground and our own web application

Every row compares the same papers. **Passed** means the answer that was written down before anything was read.

| Where it ran | Tested | Patram alone | Patram + orchestration | Passed, ours |
|---|---|---|---|---|
| **BharatGen Playground:** new trucks, papers in other layouts | 60 trucks | 30 passed; **22 of 36** problem trucks let go | **51 passed; 0 of 36** let go | 85% |
| **BharatGen Playground:** the pack for the jury | 15 trucks | 7 passed; **8 of 10** let go | **14 passed; 0 of 10** let go | 93% |
| **Our web application G2B:** the same trucks ² | 60 trucks | 30 passed; 12 of 36 let go ¹ | **59 passed; 0 of 36** let go | 98% |
| **G2B:** trucks new to it, half of the papers in another layout | 72 trucks | 34 passed; 17 of 48 let go ¹ | **68 passed; 0 of 48** let go | 94% |
| **G2B:** the same pack ² | 15 trucks | 9 passed; 0 of 10 let go ¹ | **15 passed; 0 of 10** let go | 100% |
| **G2B:** every truck that ever ran in the Playground ² | 283 trucks | 141 passed; 25 of 176 let go ¹ | **280 passed; 0 of 176** let go | 99% |
| **G2B:** 96 trucks drawn to be hard ³ | 96 trucks | not tested | **84 passed; 1 of 44** let go | 88% |
| **G2B:** from the truck to the payment, three runs | 120 purchases | not tested | **120 passed; 0 of 54** problem purchases paid | 100% |
| **G2B:** 40 purchases with the troubles the organisers name | 40 purchases | 0 of 19 good ones paid, 0 of 21 bad ones | **17 of 19** good ones paid, **0 of 21** bad ones | 95% |
| **G2B online:** two testers in a browser, from the upload of the order to the payment | 10 purchases | not run | **10 ended as planned: 5 of 5** good ones paid, **0 of 5** wrong ones | 100% |

¹ Patram alone got the same pages and all rules through the hosted API: G2B itself never lets Patram decide.
² Seen, all or most, while we built G2B: these rows show equal treatment, not fresh accuracy. The 72 trucks were new.
³ Two sets of 48. At its first reading the older set let one more go, through a mistake of ours that is corrected: 2 of 44 at first sight.

**Real documents and phone photos.** Not only our own drawings: these came from Indian authorities or through a phone camera. They ran through the API and our application, not in the Playground.

| Test | Patram alone | Patram + orchestration |
|---|---|---|
| **Real:** 4 official circulars about trucks, 22 pages, Hindi and English, 30 questions | not run | 25 right, 2 wrong shown (first run; later versions 3) |
| **Real form:** 3 filled e-way bills in the government's manual, 26 values | 18 right, 8 wrong | 16 accepted and right, 3 accepted and wrong, 7 to a person (first run) |
| **Real:** 5 rulings of the Allahabad High Court, 30 values | 28 right | 30 right, after a repair made on the same five |
| **Phone:** 18 casual photos of our papers on a laptop screen, 5 trucks | 124 of 125 values right | 5 of 5 decisions right |

**Time.** One person of our team needed about 4 minutes to check one paper by hand, and 10 to 12 minutes for the three papers of a truck. Patram's looks at the same three papers take [15 to 39 seconds](#time-and-cost-of-one-truck).

In the Playground, Patram alone had all three pages and all rules in one Extract block ([`patram_alone.json`](track1/dispatch/patram_alone.json)); ours was [`workflow6.json`](track1/dispatch/workflow6.json). We submit [`workflow7.json`](track1/dispatch/workflow7.json): the same twelve looks and rules, and a look at the pages behind the three papers. On 16 more trucks with a fourth page it stopped all 6 with a foreign paper and 3 of 10 good ones; **of the pack for the jury it ran trucks 1 to 7: 6 right, neither of the 2 problem trucks let go. There the run was stopped by the Playground's daily limit** ("That is the limit for 24 hours"), not by an error of the workflow; trucks 8 to 15 and the 60 have not run with it. **Tracks 2, 3 and 4 were not tested in the Playground,** neither alone nor with orchestration: they are programs, and their results stand in the steps below.

## The process, step by step, with its results

One purchase keeps one ID from the order to the payment. Each step below says what happens, then how it did in tests. **Patram alone** means that Patram gets the same pages and decides or fills in by itself. **Patram + orchestration** is G2B: Patram reads, engines check, Patram words the result.
Cases are new to the program unless a line says otherwise, and papers are drawn by us unless it says public. How to click through all this: [`WALKTHROUGH.md`](WALKTHROUGH.md). All of it on two pages: [the write-up](writeup/G2B.pdf).

### 1. Order or contract

The purchase order or contract is uploaded, written in G2B, or arrives as a copy (CC) of the mail to the vendor. Every later paper is held against it: vendor, articles, prices, quantities.

| 40 new orders | Patram alone | Patram + orchestration |
|---|---|---|
| Values read right | 1,148 of 1,169, the reading is Patram's | the same, and a person confirms the order |
| Invoices that break the order, stopped | not tested | **223 of 224** |
| Invoices that keep to it, not stopped | not tested | 35 of 39 |

**Progress:** in use. Among 114 mailed pages all 40 orders and contracts were recognised, and none of the 74 others was taken for one.

### 2. Papers come in and find their place (Track 1)

Papers come by email, folder, phone or upload. Patram says what each page is, and rules match it with its truck. **Upload Any Document** makes vendors and the company profile out of papers, so nobody types them.

| | Patram alone | Patram + orchestration |
|---|---|---|
| Kind of page named right (120) | **119** | an incomplete set waits for a person |
| Vendor and company papers entered right (42) | not tested | **41**, 1 to a person, 0 wrong |

**Progress:** the first set of 42 papers gave 36 right and 1 wrong; after the repair a second set was drawn and read once, the one in the table. A bank account always waits for a person.

### 3. May the truck leave? (Track 1)

Patram reads invoice, e-way bill and lorry receipt; rules compare them: GO, HOLD or PERSON. A GO is mailed to truck owner, driver, gate and purchase desk.

| | Patram alone, best of three ways of asking | Patram + orchestration |
|---|---|---|
| **60 trucks, papers in other layouts**, `workflow6.json`, through the API | 36 right, 1 of 36 problem trucks let go, 17 of 24 clean ones stopped | **53 right, 0 of 36 let go, 5 of 24 stopped** |
| The same 60 in the BharatGen Playground itself | 30 right, **22 of 36 let go**, 4 of 24 stopped (one way of asking) | **51 right, 0 of 36 let go, 6 of 24 stopped** |
| The [pack of 15 trucks](track1/dispatch/pack/README.md) in the Playground | 7 right, 8 of 10 let go, 0 of 5 stopped | **14 right, 0 of 10 let go, 1 of 5 stopped** |
| 75 trucks in the Playground, `workflow4.json`, one layout | not run there | 74 right, 0 of 52 let go, 1 of 23 stopped |
| 504 trucks at the gate of the application, one layout, read once before by an older version | not run | 497 right, 0 of 312 let go, 3 of 192 stopped |
| [48 trucks drawn to be hard](track1/dispatch/HISTORY.md#96-trucks-drawn-to-be-hard-28-december-2026) | not run | 40 right, **1 of 24 let go**, 6 of 24 stopped |

**Progress:** `workflow4.json` was right on every truck of one layout, but on only 15 of 30 in other layouts. `workflow5.json` had 28 of 30 through the API and 24 of 30 in the Playground. With `workflow6.json` all 60 trucks and the pack of 15 ran in the Playground. `workflow7.json`, the one we submit, also sees a foreign paper behind page 3.
With 0 of 36, the true share let go is below about 8% (95% confidence), not zero.

### 4. The truck at the gate (Track 1)

The gate camera takes a picture. Patram reads the number plate twice, and the rules compare it with the papers and the day of arrival.

| | Patram alone | Patram + orchestration |
|---|---|---|
| Trucks recognised, number read right (18 drawn films) | not tested | **18 of 18** |
| Films without a truck where one was reported (12) | not tested | **0** |
| Number plates in the whole-way test (40) | not tested | **36 right**, 4 under mud went to a person |

The pictures come from a folder, a recording, a live camera, or a web address where the camera's cloud puts them; the online demo reads an example cloud, <https://camera-g2b.muwahid.org>, every few seconds. If the papers of a truck were never sent, the person at the gate hands them in on **Manual Gate Clearance**, one file for each document that the driver carries; they join the other papers in the inbox.

**Progress:** two real camera recordings, of a car and a bus, were tried as well. Not tried at a real gate.

### 5. The archive answers and compares (Track 2)

Every paper is filed. Ask in English or Hindi, and the answer names its page. A new contract or price memo is compared with all invoices, old ones too.

| | Patram alone | Patram + orchestration |
|---|---|---|
| Questions about circulars: wrong answers shown | 24% with page pictures (28% with plain OCR text) | **6%** |
| 80 answerable questions: right | 66% (52% with plain OCR text) | **72%** |
| 66 new, harder questions with rules, 26 of them in Hindi | not run; the version before had 49 right, 7 wrong shown | **54 right, 1 wrong shown** |
| Invoice against contract and price memo, 42 new cases | 7 right | **36 right**, 0 of 22 problem invoices let through |

**Progress:** six sets of new questions, each followed by a repair ([table](track2/README.md#new-questions-each-set-run-once)). **On a public benchmark we show no gain over OCR.**

### 6. Is the invoice right? (Track 3)

Patram reads every value. Code checks GST, sums, rounding, check digits and doubles. Each value is accepted, to be looked at, or not readable.

| | Patram alone | Patram + orchestration |
|---|---|---|
| Wrong or damaged invoices approved (212) | 18 | **2** |
| Correct invoices approved without a person (188) | 14 | **176** |
| Wrong values taken as right (9,549 accepted by G2B) | 589 | **8** |
| Correct public invoices approved without a person (120, version 2 of the reader) | 69.2% | **95.0%** |

**Progress:** 18 sets, 1,060 invoices, each read once: 3 of 430 wrong ones approved. **Still open:** the CORD-v2 benchmark, and a new public set for the newest version.

### 7. Into the books (Track 4)

A bill becomes a line in the purchase register and entries in one journal. From the journal come 15 reports, histories of payments and GST, and files for Tally.

| | Patram alone | Patram + orchestration |
|---|---|---|
| Bills with a wrong value taken as sure (288 new bills, 60 in Hindi) | 87 | **7** |
| The 60 newest Hindi bills | 35 | **4**, no wrong amount |
| Faulty bills stopped (73) | does not check | **73** |
| Questions about the books (65) | 16 | **62** |

**Progress:** the Hindi reader was repaired once (10 wrong bills with the version before, 4 after). A second bookkeeping program, Beancount, adds the reports up to the same figures. No accountant has checked them.

### 8. The payments: goods and transport

Goods are paid only for a verified purchase, to an account that a person confirmed, by hand or automatically within your limits. The transport is a second payment: weight and route from the lorry receipt, times the agreed price.

| | Patram alone | Patram + orchestration |
|---|---|---|
| From the truck to the payment, three runs of 40 trucks | not run | **120 ended as they should; 0 of 54 problem purchases paid** |
| Transport: right decision and amount (60 receipts) | not run | **58**, 2 left to a person, 0 wrong payments |
| Bank account read from a passbook or cheque (30 pictures) | 2 wrong at one look | 19 right, 10 to a person, **1 wrong**; that is why a person must confirm every account |

**Progress:** payments run in a sandbox only, on purpose. Real payments need the bank's production API.

### 9. All of it as one application

| 40 purchases with [the troubles the organisers name](suite/whole/LOG.md) | Patram alone | Patram + orchestration |
|---|---|---|
| Problem purchases paid (21) | 0 | **0** |
| Good purchases paid (19) | 0, it says no to all 40 | **17**, the other 2 waited for a person |

**Two testers, 28 December 2026.** Each led five purchases through <https://g2b.muwahid.org> in a browser, page by page, beginning with the upload of a purchase order. The testers were AI agents, the papers were drawn, and the bank was the test bank.

| Purchase | What was wrong on purpose | Where it ended |
|---|---|---|
| 5 of 10 | nothing | **paid**, all five |
| Chambal Cables | another truck number on the lorry receipt | held at the gate |
| Betwa Paints | e-way bill ended eight days before the truck came | held at the gate |
| Tungabhadra Oils | price above the order: Rs 2,480 instead of Rs 2,390 | not paid, held by its order |
| Tapi Glassware | 19 packages invoiced, 13 ordered | not paid, held by its order |
| Ghaggar Plastics | the invoice asks for another bank account | not paid, held at the payment |

The decisions were right; the pages had faults, which were repaired the same night and have tests now ([list](DETAILS.md#what-two-testers-found)).

**Progress:** in use online with more than 100 simulated purchases. **Still open:** real users.

## Why orchestration: right papers and wrong papers, side by side

Patram **reads** well: 99.2% of the values on 126 trucks were right at the first look. Asked whether the truck may leave, it says GO to almost all of them:

| Right decisions | Patram alone, asked for one word | Patram alone, with its own values and all rules, step by step | Patram + engines |
|---|---|---|---|
| Right papers, the truck may leave (48 trucks) | 48 | 29 | **48** |
| Wrong papers, the truck must be held: values that do not fit, papers altered or missing (78 trucks) | **0**, all 78 were let go | 56, and 7 were let go | **78** |
| The 48 right trucks again, one value hidden: a person must look | **3**, the other 45 were let go | 8, and 4 were let go | **48** |
| **All 174** | **51 (29%)** | **93 (53%)** | **174 (100%)** |

The equal first row is not a strength of Patram alone: the right trucks pass, and the wrong ones pass with them. A check is worth something only if it stops the wrong ones.
These papers are drawn, have one layout, and were read through the API with the rules of `workflow4.json`. 100% here does not mean never wrong: one clean truck was stopped in the Playground. All eight tests of Patram alone, and what it does with room to reason: [details](DETAILS.md#1-we-tested-patram-alone-first).

## How it works

1. **Patram reads.** It copies what is printed and never decides. It looks at each truck paper three times, with the questions worded differently, and once more at the long codes: 12 looks at a truck.
2. **An engine works it out.** Fixed rules compare the papers, a solver (Z3) finds the smallest repair, DuckDB calculates over tables. A value counts only if two looks agree on it, or if another paper of the same truck settles the doubt.
3. **Patram puts it into words.** Code lets the words through only if every number in them comes from the engine. If not, Patram gets the reason and one more try; after that the plain sentences of the engine are shown.

**GO** means that the papers agree. **HOLD** means that two papers contradict each other or a rule is broken, and the rule is named. **PERSON** means that a value is missing, altered or not certain.

Around this stand 15 independent modules, joined by the screens and by one table of transactions with one ID. One gateway holds the key, keeps to the call limit and saves every raw answer. Behind it can stand the hosted API or Patram's open weights on your own GPU. [All engines](DETAILS.md#2-what-we-built-around-it)

## Three times it refused to guess

These are three trucks of the pack below. All three went to a person, in the Playground and through the API.

| On the paper | What Patram read | Patram alone | Our workflow |
|---|---|---|---|
| ![The vehicle number is struck out and another one is written beside it](docs/walkthrough/pack_12.png) | RJ09CD4406 at all three looks, and "a value is altered". The e-way bill says RJ09CD9406 | GO | **PERSON:** "A value on the lorry receipt is struck out, smudged or covered" |
| ![The last valid day is covered by a dark bar](docs/walkthrough/pack_13.png) | no last valid day, at all three looks | HOLD | **PERSON:** "valid until on the e-way bill missing" |
| ![A weighbridge slip lies in the place of the lorry receipt](docs/walkthrough/pack_15.png) | "WEIGHBRIDGE SLIP". Its vehicle number even matches | GO | **PERSON:** the check "This paper is the lorry receipt" fails |

## What sets G2B apart

- **It says "I am not sure".** A doubtful value goes to a person, and is never guessed.
- **Clean papers need no person.** Automatic start and automatic payment are switches; both are off until you turn them on.
- **Every rupee can be traced to its papers,** through one ID and one journal for the whole company. Truck company, distributor and operations have their own accounts, and a root account stands above them.
- **Your data can stay with you:** Patram's open weights run on your own GPU.

All 18 steps, and which of them are new: [details](DETAILS.md#one-delivery-from-the-truck-to-the-payment). The accounts: [details](DETAILS.md#one-company-several-accounts).

## Try it

- **Video, 3 minutes:** https://youtu.be/6277zZ02pHo
- **Online, nothing to install:** https://g2b.muwahid.org, button **Demo only**. In English or Hindi (menu, forms and the most used words).
- **All test results, case by case, without an account:** https://g2b.muwahid.org/#/results
- **How to use it,** from the address and the login to a paid purchase: [`WALKTHROUGH.md`](WALKTHROUGH.md).
- **The workflow in the Playground,** three trucks with pictures: [`track1/dispatch/WALKTHROUGH.md`](track1/dispatch/WALKTHROUGH.md). The [pack of 15 trucks](track1/dispatch/pack/README.md) costs 975 of the 1,000 credits of a new account; its expected answers were written before any paper was read.
- **On your computer,** without a key or a GPU:

```bash
git clone --depth 1 https://github.com/syehsyoh-dokling/G2B-Patram-Competition.git      # 1.2 GB: every test paper is in it
cd G2B-Patram-Competition
pip install -r track2/requirements.txt -r track4/requirements.txt -r suite/requirements.txt
python suite/run.py            # open http://127.0.0.1:8100, "Enter the demo"
python suite/simulate.py       # or: a company with 111 purchases, about five minutes; then http://127.0.0.1:8400
```

The demo replays answers that Patram gave for the sample papers; everything after the answers is the real program. For your own papers use `--mode own` (Patram on your GPU) or `--mode hosted`.

## The four tracks

| Track | What it does | Results |
|---|---|---|
| 1 Playground: [`track1/dispatch`](track1/dispatch/README.md) | invoice + e-way bill + lorry receipt: may the truck leave? | steps 2 to 4 |
| 2 Documents: [`track2`](track2/README.md) | answers questions about circulars and names the page | step 5 |
| 3 Zero silent errors: [`track3`](track3/README.md) | GST invoice: approve, flag or review, a status for every value | step 6 |
| 4 Built for Bharat: [`track4`](track4/README.md) | supplier bills to a purchase register for a small shop | step 7 |

### What the checklist asks for, and where it is

| Track | Asked for | In this repository |
|---|---|---|
| 1 | the workflow file | [`track1/dispatch/workflow7.json`](track1/dispatch/workflow7.json) |
| all | write-up of at most two pages | [All four tracks together](writeup/G2B.pdf), [Track 1](writeup/TRACK1.pdf), [Track 2](writeup/TRACK2.pdf), [Track 3](writeup/TRACK3.pdf), [Track 4](writeup/TRACK4.pdf) |
| 1 | at least 15 test cases, with the expected outcome written before the run | [15 trucks as PDF](track1/dispatch/pack/README.md) with [`expected.csv`](track1/dispatch/pack/expected.csv) |
| 1 | a results table | [in the Playground itself](track1/dispatch/README.md#in-the-playground-itself), with the version of the workflow beside every run |
| 2 | a system that answers with page citations, a public benchmark, another way of reading | [`track2/README.md`](track2/README.md), [public benchmark](track2/README.md#a-public-benchmark), plain OCR as the other way |
| 3 | accept, review or abstain for every answer; accuracy against the share sent to a person; failures | [`track3/README.md`](track3/README.md), [the trade-off](track3/README.md#accept-more-or-be-wrong-less), [where it fails](track3/README.md#where-it-fails) |
| 4 | a working product, 30 target documents or more, accuracy for each field | [`track4/README.md`](track4/README.md), [details](track4/DETAILS.md) |
| 4 | pages a minute, response time, cost for 1,000 pages, quantisation, on a stated GPU | [speed and cost](track4/DETAILS.md#speed-and-cost-on-a-stated-gpu) |
| all | one script that prints the results | [below](#repeat-the-results), without a key or a GPU |

**Public and official papers.** The organisers give no test papers for trucks, and the rules forbid real PAN and bank data, so most of our papers are synthetic. We also tested 120 public invoices, the government's three sample e-way bills, four official circulars and five court rulings.
The official form is clearly harder than ours: in the first run 3 of its 26 values were accepted and wrong. Phone photos taken casually are read well too: 124 of 125 values right on 18 photos of our sheets on a screen. [Table](DETAILS.md#4-synthetic-papers-beside-public-and-real-ones)

## Time and cost of one truck

| | |
|---|---|
| In the Playground | 65 credits: 13 looks at 5 credits; the rules are free |
| Hosted API, 11 looks one after another (`workflow4.json`, one look less) | 15 to 39 seconds (median of three sets, waiting for the network and the server included; `python track1/dispatch/timing.py`) |
| Your own GPU (Tesla T4, 4-bit) | **not measured for this workflow.** Our estimate is about 2 minutes and 1 INR: 12 looks x 11.5 seconds, the average time of a question in [Track 4](track4/DETAILS.md#speed-and-cost-on-a-stated-gpu), at 30 INR an hour |
| By hand | about 4 minutes for one paper, 10 to 12 minutes for the three papers of a truck. One person of our team tried it; a dispatch clerk may be faster or slower. We found no published number |

## Why it matters

Clerks compare these papers by eye. One wrong character is easy to miss and expensive:

- The e-way bill said 3552, the truck was 5332. It was stopped in May 2018; the penalty was cancelled in January 2024, more than five years later ([Allahabad High Court](https://www.livelaw.in/pdf_upload/hindustan-herbal-cosmetics-tax-515024.pdf)).
- HR-46C instead of HR-58C: ₹59,00,000 demanded in January 2025. The order was cancelled in March 2025, and the office had to decide again ([Allahabad High Court](https://indian-high-court-judgments.s3.ap-south-1.amazonaws.com/data/pdf/year=2025/court=9_13/bench=cisdb_16012018/UPHC010847452025_1_2025-03-07.pdf)).
- A wrong vehicle number without a satisfactory explanation: a penalty of ₹5,01,322 was upheld ([report on the GST Appellate Tribunal, Lucknow](https://taxguru.in/goods-and-service-tax/incorrect-vehicle-number-bill-without-satisfactory-explanation-attracts-gst-penalty-gstat-lucknow.html)).
- 156.21 million e-way bills were made in October 2026 alone ([IBEF](https://www.ibef.org/news/e-way-bill-generation-hits-record-156-21-million-in-october-rising-23-14-year-on-year)).

These are published cases. We have not interviewed clerks, and we do not know how often papers are wrong.

## Known limits

- **Mostly synthetic papers.** We have not tested printed papers photographed with a phone, or a full set of real truck papers with handwriting and stamps.
- **A number with the same digit several times in a row** is Patram's weak spot: 1118 is easily read as 118 or 11118. One receipt with a digit too many passed as right. A second problem truck passed the same day through a mistake of ours, which is corrected.
- **Pages behind the papers.** `workflow7.json` looks at pages 4 to 8 and calls a person if a paper of another truck lies there. It sometimes takes a harmless weighment slip for a lorry receipt: 2 of 10 good trucks.
- **The app on a phone** is built and can be installed, but we have not tried it on a real phone at a real gate.
- **No users yet.** The time by hand comes from one person of our team, not from a clerk at work. In the runs from truck to payment the person was played by a program.
- **Not run yet:** the CORD-v2 benchmark of Track 3.
- **Weaker spots:** Hindi bills (4 of 60 with a wrong date or shop name taken as sure, no wrong amount) and hard questions about documents (12 of 66 without a right answer, 11 of them with none).
- **Languages:** documents are read best in English and Hindi. Questions in Gujarati, Tamil, Bengali, Telugu and Kannada were 7 of 12 right at first; after a repair 20 of 20 new ones, but only about bills and terms like ours.
- **Not worked out:** GST on transport, discounts in the contract check, several companies in one installation.
- **The reports are drafts.** Each follows an [Indian rule or form](DETAILS.md#the-indian-rules-behind-the-papers-and-reports), and a second bookkeeping program adds them up to the same figures. No accountant, bank or tax office has checked them, and G2B files nothing.

The full list: [details](DETAILS.md#known-limits).

## Repeat the results

Every raw answer of Patram is saved, so the tables can be made again without a key or a GPU:

```bash
python track1/dispatch/evaluate.py                    # Track 1
python track2/evaluate.py                             # Track 2, one to two minutes
python track3/evaluate.py                             # Track 3
python track4/run_track4.py --version 5 --own         # Track 4: the 288 new bills
python track4/run_track4.py --version 6 --own         # Track 4: the 60 newest Hindi bills
python track4/crosscheck.py                           # Track 4: the reports against Beancount (pip install beancount==3.2.3)
python track4/crosscheck_tax.py                       # Track 4: the tax returns and bank forms, worked out a second time
python suite/measure_order_mail.py                    # is a mailed page an order, a contract or an invoice: 114 pages
python suite/measure_orders.py                        # purchase orders: 40 papers and the invoices held against them
python suite/check_walkthrough.py                     # the application follows WALKTHROUGH.md in Chrome (pip install websockets)
python suite/flow_test.py --log third                 # the last 40 trucks, from the gate to the payment of the transport
python suite/whole_test.py --log                      # G2B as one application: 40 purchases with the troubles that the organisers name
python suite/scenarios/play.py                        # 93 cases, from the best to the worst; the application stays open, filled with them
python -m pytest -q tests track2 track4               # about four to seven minutes
```

[All commands](DETAILS.md#repeat-the-results), and [how to run Patram on your own GPU](DETAILS.md#self-hosting).

## Data and licences

**The code and the papers we drew are free to use under the [MIT licence](LICENSE).** What others made keeps its own: Patram 1.5 the licence of BharatGen; the public invoices, the benchmark pages and the gate films we tested with are under CC BY 4.0 (sources in the README of each track).

All documents in this repository are synthetic or openly licensed. The official manual, the circulars and the rulings are not in it; the programs name their public addresses. No real Aadhaar, PAN, bank or medical documents are used. The application uses the fonts Barlow and Barlow Condensed (SIL Open Font License 1.1, `suite/static/fonts/OFL.txt`).
