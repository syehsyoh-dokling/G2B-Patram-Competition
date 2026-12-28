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

## The result

On new cases. "Patram alone" got the same pages; for trucks it is the best of three ways of asking it, unless the row says otherwise.

| | Patram alone | G2B |
|---|---|---|
| **60 new trucks, papers in other layouts**, `workflow6.json`, the one we submit, through the API | 36 right, 1 of 36 let go, 17 of 24 stopped | **53 right, 0 of 36 let go, 5 of 24 stopped** |
| **Trucks, an earlier workflow in the BharatGen Playground** (75, `workflow4.json`, one layout) | not run there | **74 of 75 right, 0 of 52 problem trucks let go, 1 of 23 clean trucks stopped** |
| Trucks through the API (126) | 85 right, 7 of 78 let go, 19 of 48 stopped | **126 right, 0 of 78 let go, 0 of 48 stopped** |
| **The 72 newest trucks**, half of the papers with box names that nothing had seen ("Usable up to", "Moved by truck"), at the gate of G2B | 34 right, 17 of 48 let go, 12 of 24 stopped (one way of asking) | **68 right, 0 of 48 let go, 2 of 24 stopped.** The Playground workflow alone, on the same answers: 52 right, 0 let go, 16 stopped |
| 504 trucks, one layout, at the gate of G2B (read once before by an older version) | not run | **497 right, 0 of 312 let go, 3 of 192 stopped** |
| [Every truck that ran in the Playground, sent to the application too](suite/playground/LOG.md) (255). Most were seen while we built it, so this shows the same treatment, not fresh accuracy | 126 right, 20 of 158 let go, 59 of 97 stopped | In the Playground, all versions: 235 right, 0 let go, 16 stopped. **In G2B: 253 right, 0 of 158 let go, 1 of 97 stopped** |
| [96 trucks drawn to be hard](track1/dispatch/HISTORY.md#96-trucks-drawn-to-be-hard-28-december-2026), sent to G2B on 28 December: a digit three to five times in a row in the e-way bill number, or a fourth page behind the papers | not run | 84 right, **1 of 44 let go**, 8 of 52 stopped |
| Trucks with one value covered or struck out (48) | 4 let go; 45 if it is asked for one word | **0 let go, all to a person** |
| Wrong invoice values accepted (24,276) | 1,009 | **12** |
| Wrong or damaged invoices approved, the newest eight sets (212) | 18, and only 14 of 188 correct ones approved | **2, and 176 of 188 correct ones approved** |
| Correct public invoices approved without a person (120, version 2 of the reader; an earlier public set gave 70.8%, the newest version has had no new public set) | 69.2% | **95.0%** |
| Bills with a wrong value taken as sure (288, 60 of them Hindi) | 87 | **7** |
| Questions about the books (65) | 16 | **62** |
| Table questions, right number (26) | 21 | **26** |
| Does the invoice keep to its contract and memos? (42) | 7 | **36** |
| The whole way, truck to payment (three runs of 40 trucks) | not run | **120 ended as they should; 0 of 54 problem purchases paid** |
| The whole application, 40 purchases with [the troubles the organisers name](suite/whole/LOG.md) | no to all 40 | **38 ended right; 0 of 21 problem purchases paid; 2 good ones waited for a person** |
| The transport of the last 40 trucks, to the payment | not run | **18 of 18 due paid with the right amount; 0 of 22 others paid** |

With 0 of 52, the true share let go in the Playground is below about 6%, not zero.
The 60 trucks include forms that no version had ever seen: with one of those on the truck 27 of 34 were right, without 26 of 26. All seven misses went to a person.
In the Playground itself 32 of the 60 have run so far: 28 right, 0 of 18 let go, 2 of 14 clean trucks stopped. Then its limit for 24 hours was reached. The version before, `workflow5.json`, had only 24 of 30 right there, although our test through the API had said 28: [what went wrong](track1/dispatch/README.md#in-the-playground-itself).

### Right papers and wrong papers, side by side

Patram **reads** well: 99.2% of the values on 126 trucks were right at the first look. Asked whether the truck may leave, it says GO to almost all of them:

| Right decisions | Patram alone, asked for one word | Patram alone, with its own values and all rules, step by step | Patram + engines |
|---|---|---|---|
| Right papers, the truck may leave (48 trucks) | 48 | 29 | **48** |
| Wrong papers, the truck must be held: values that do not fit, papers altered or missing (78 trucks) | **0**, all 78 were let go | 56, and 7 were let go | **78** |
| The 48 right trucks again, one value hidden: a person must look | **3**, the other 45 were let go | 8, and 4 were let go | **48** |
| **All 174** | **51 (29%)** | **93 (53%)** | **174 (100%)** |

The equal first row is not a strength of Patram alone: the right trucks pass, and the wrong ones pass with them. A check is worth something only if it stops the wrong ones.
These papers are drawn and were read through the API. 100% here does not mean never wrong: one clean truck was stopped in the Playground. All eight tests of Patram alone, and what it does with room to reason: [details](DETAILS.md#1-we-tested-patram-alone-first).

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

## One delivery, from the truck to the payment

One ID follows the trip through all four tracks:

| | Step | Track |
|---|---|---|
| 1 | The papers come in by email, a folder or the mobile app. G2B sorts the pages and matches them with the right truck | 1 |
| 2 | Patram reads the three papers, engines check them: GO, HOLD or PERSON. If not GO: the reason, the smallest repair, and what courts and offices say about this mistake | 1 |
| 3 | The go-ahead goes by email to the truck owner, driver, gate guard and purchase desk. It is withdrawn if the papers stop passing | 1 |
| 4 | The gate camera takes the truck's picture. Patram reads the number plate; another truck means HOLD | 1 |
| 5 | Every paper goes into an archive that answers questions in English or Hindi and names the page. A new price memo is compared with all invoices, old ones too | 2 |
| 6 | The invoice is checked against the contract, the price memos and the GST rules. Each value gets a status: accepted, look at it, or not readable. Invoices without a truck can come in here as well | 2, 3 |
| 7 | The purchase is entered in the books, with 15 reports, histories of payments and GST, and files for Tally | 4 |
| 8 | The goods are paid, only for a verified purchase, by hand or automatically within limits you set | all |
| 9 | The transport is paid too: Patram reads the lorry receipt, the engine works out the amount from the agreed price, a person approves | all |

**What sets G2B apart**

- **It says "I am not sure".** A doubtful value goes to a person, and is never guessed.
- **Clean papers need no person.** Automatic start and automatic payment are switches; both are off until you turn them on.
- **Every rupee can be traced to its papers,** through one ID and one journal for the whole company. Truck company, distributor and operations have their own accounts, and a root account stands above them.
- **Your data can stay with you:** Patram's open weights run on your own GPU.

**Note:** during development, payments run only in a sandbox. To use G2B for real payments, it has to be connected to the bank's production API.

All 18 steps, and which of them are new: [details](DETAILS.md#one-delivery-from-the-truck-to-the-payment). The accounts: [details](DETAILS.md#one-company-several-accounts).

## Try it

```bash
git clone --depth 1 https://github.com/syehsyoh-dokling/G2B-Patram-Competition.git      # 1.2 GB: every test paper is in it
cd G2B-Patram-Competition
```

**In the Playground, with a new account.** Import [`track1/dispatch/workflow6.json`](track1/dispatch/workflow6.json) and add the PDF files of the [pack of 15 trucks](track1/dispatch/pack/README.md).
The whole pack costs 900 of the 1,000 credits of a new account. The expected answers were written before any paper was read.

**On your computer, without a key or a GPU.** This scores the saved answers of Patram again:

```bash
pip install -r track2/requirements.txt -r track4/requirements.txt -r suite/requirements.txt
python track1/dispatch/evaluate.py
```

**The application, also without a key or a GPU:**

```bash
python suite/run.py            # open http://127.0.0.1:8100, "Enter the demo", "Check the mail now"
                               # or "Test results (demo only): see here" on the same page: every track, every case with its paper, no account
```

"Enter the demo" opens the root account. The buttons below it open the demo as the truck company, the distributor or operations.

The demo replays answers that Patram gave for the sample papers; everything after the answers is the real program. For your own papers use `--mode own` (Patram on your GPU) or `--mode hosted`.

**With pictures, step by step:** [`WALKTHROUGH.md`](WALKTHROUGH.md).

How to use G2B every day, from the first setting to a finished purchase: [`suite/WALKTHROUGH.md`](suite/WALKTHROUGH.md).

**It can start earlier, with the purchase order.** Upload one, write one in G2B, or put the mailbox of G2B in the copy (CC) when you mail it to your vendor. Every invoice is then compared with it (vendor, articles, prices, quantities), and a purchase waits until every paper you ticked is there.
On 40 new drawn orders, 1,148 of 1,169 values were read right, and 223 of 224 invoices that break their order were stopped. [How it works](suite/README.md#the-purchase-order-what-every-purchase-is-held-against)

To see the scenes of the video about the archive and the status of a truck again, without a key: `python suite/record_scenes.py`. With `--check` it plays all thirteen and compares them.

**A company with 111 purchases, without a key:** `python suite/simulate.py` fills the demo through its own API in about five minutes, so every page of the menu has something to show: payments that are paid, waiting, approved, returned by the bank or refused, trucks that are held or still on the road, orders, transport, customer bills and the books. With `--check` it compares each of the 50 new purchases with the end that was written down before. All papers are drawn and a program plays the person. The same data opens at https://g2b.muwahid.org with the button "Demo only", as long as the laptop behind it is on.

## The four tracks

| Track | What it does | Main result on pages not used for building |
|---|---|---|
| 1 Playground: [`track1/dispatch`](track1/dispatch/README.md) | invoice + e-way bill + lorry receipt: may the truck leave? | see the first rows [above](#the-result) |
| 2 Documents: [`track2`](track2/README.md) | answers questions about circulars and names the page | wrong answers shown fall from 28% (plain OCR text) to 6%; 72% of 80 answerable questions right, against 52%. On 66 new, harder questions 54 right and 1 wrong shown. On a public benchmark: no gain over OCR |
| 3 Zero silent errors: [`track3`](track3/README.md) | GST invoice: approve, flag or review, a status for every value | 400 new invoices: 2 of 212 wrong ones approved, 176 of 188 correct ones approved without a person, 8 of 9,549 values accepted and wrong (Patram alone: 589) |
| 4 Built for Bharat: [`track4`](track4/README.md) | supplier bills to a purchase register for a small shop | a wrong value got through on 7 of 288 new bills, 5 of them among the 60 in Hindi (Patram alone: 87). After a repair, on 60 newer Hindi bills: 4, where the older version let 10 through. All 73 faulty bills were stopped, 185 of 215 correct ones needed nobody |

### What the checklist asks for, and where it is

| Track | Asked for | In this repository |
|---|---|---|
| 1 | the workflow file | [`track1/dispatch/workflow6.json`](track1/dispatch/workflow6.json) |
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
| In the Playground | 60 credits: 12 looks at 5 credits; the rules are free |
| Hosted API, 11 looks one after another (`workflow4.json`, one look less) | 15 to 39 seconds (median of three sets, waiting for the network and the server included; `python track1/dispatch/timing.py`) |
| Your own GPU (Tesla T4, 4-bit) | **not measured for this workflow.** Our estimate is about 2 minutes and 1 INR: 12 looks x 11.5 seconds, the average time of a question in [Track 4](track4/DETAILS.md#speed-and-cost-on-a-stated-gpu), at 30 INR an hour |
| By hand | about 2 to 4 minutes a paper, so 6 to 12 minutes for the three papers of a truck. This is the rough figure of one person of our team, not of a dispatch clerk. We found no published number |

## Why it matters

Clerks compare these papers by eye. One wrong character is easy to miss and expensive:

- The e-way bill said 3552, the truck was 5332. It was stopped in May 2018; the penalty was cancelled in January 2024, more than five years later ([Allahabad High Court](https://www.livelaw.in/pdf_upload/hindustan-herbal-cosmetics-tax-515024.pdf)).
- HR-46C instead of HR-58C: ₹59,00,000 demanded in January 2025. The order was cancelled in March 2025, and the office had to decide again ([Allahabad High Court](https://indian-high-court-judgments.s3.ap-south-1.amazonaws.com/data/pdf/year=2025/court=9_13/bench=cisdb_16012018/UPHC010847452025_1_2025-03-07.pdf)).
- A wrong vehicle number without a satisfactory explanation: a penalty of ₹5,01,322 was upheld ([report on the GST Appellate Tribunal, Lucknow](https://taxguru.in/goods-and-service-tax/incorrect-vehicle-number-bill-without-satisfactory-explanation-attracts-gst-penalty-gstat-lucknow.html)).
- 156.21 million e-way bills were made in October 2026 alone ([IBEF](https://www.ibef.org/news/e-way-bill-generation-hits-record-156-21-million-in-october-rising-23-14-year-on-year)).

These are published cases. We have not interviewed clerks, and we do not know how often papers are wrong.

## Known limits

- **Mostly synthetic papers.** We have not tested printed papers photographed with a phone, or a full set of real truck papers with handwriting and stamps.
- **A number with the same digit several times in a row** is Patram's weak spot: 1118 is easily read as 118 or 11118. One receipt with a digit too many passed as right, the only problem truck that G2B has let go in these tests.
- **No users yet.** We do not know how many minutes a clerk needs for a truck today. In the runs from truck to payment the person was played by a program.
- **Not run yet:** 28 of the 60 new trucks and the pack of 15 with `workflow6.json` in the Playground, and the CORD-v2 benchmark of Track 3.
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
python suite/check_walkthrough.py                     # the application follows suite/WALKTHROUGH.md in Chrome (pip install websockets)
python suite/flow_test.py --log third                 # the last 40 trucks, from the gate to the payment of the transport
python suite/whole_test.py --log                      # G2B as one application: 40 purchases with the troubles that the organisers name
python suite/scenarios/play.py                        # 93 cases, from the best to the worst; the application stays open, filled with them
python -m pytest -q tests track2 track4               # about four minutes
```

[All commands](DETAILS.md#repeat-the-results), and [how to run Patram on your own GPU](DETAILS.md#self-hosting).

## Data and licences

All documents in this repository are synthetic or openly licensed. The official manual, the circulars and the rulings are not in it; the programs name their public addresses. No real Aadhaar, PAN, bank or medical documents are used. The application uses the fonts Barlow and Barlow Condensed (SIL Open Font License 1.1, `suite/static/fonts/OFL.txt`).
