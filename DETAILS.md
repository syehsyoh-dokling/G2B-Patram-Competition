# G2B in detail

The long version of the [README](README.md): every test, engine, step, rule and command. The results of each track are in the README of its folder.

## From Patram alone to G2B

### 1. We tested Patram alone first

Each time Patram got the same pages or data and was asked for the decision or the answer.

| What we asked Patram alone | Result |
|---|---|
| May this truck leave? One word about one picture (126 new trucks) | 48 right (38.1%). **All 78 problem trucks were let go** |
| The same trucks, its own values, all rules and room to reason | 85 right (67.5%). 7 of 78 problem trucks let go, 19 of 48 clean trucks stopped |
| Accept or doubt each value of a GST invoice (24,276 values) | 1,009 wrong values accepted |
| Approve correct public invoices (120) | 69.2% approved |
| Read supplier bills into the purchase books (288 new bills) | a wrong value got through on 87 bills |
| Answer questions about the purchase books (65) | 16 right |
| Work out the answer from a table on a page (26) | 21 right |
| Does this invoice keep to its contract and price memos? (42) | 7 right |

But Patram **reads** well: 99.2% of the values on the 126 trucks were right at the first look. So reading is its job, and deciding is not.

**Right papers and wrong papers, side by side.** We gave the same trucks to Patram alone and to Patram with our engines. For the last row we took the 48 clean trucks and spoiled one important value on each: covered by a bar, a stamp or ink, scratched out, or struck out with another value beside it.

| Right decisions | Patram alone, asked for one word | Patram alone, with its own values and all rules, step by step | Patram + engines |
|---|---|---|---|
| Right papers, the truck may leave (48 trucks) | 48 | 29 | **48** |
| Wrong papers, the truck must be held: values that do not fit, papers altered or missing (78 trucks) | **0**, all 78 were let go | 56, and 7 were let go | **78** |
| The 48 right trucks again, one value hidden: a person must look | **3**, the other 45 were let go | 8, and 4 were let go | **48** |
| **All 174** | **51 (29%)** | **93 (53%)** | **174 (100%)** |

**The equal first row is not a strength of Patram alone.** It says GO to almost every truck, so the right ones pass and the wrong ones pass with them. A check is worth something only if it stops the wrong ones, and there the engines make the whole difference. Under a stamp on the invoice total, Patram's first look even wrote down a total that is not on the paper, on all 6 such invoices; the engines sent all 6 to a person.

These are drawn papers, read through the API. The hidden ones were fixed on 26 December 2026 before the first reading and read once. 100% here does not mean never wrong: one clean truck was stopped in the Playground, see part 3.
Of the 48 hidden ones the Playground's own formulas would put 4 on HOLD instead of sending them to a person; those trucks stay too.
With room to reason Patram alone does better, as the first table says: [three ways of asking it](track1/dispatch/README.md#patram-alone-with-a-fair-chance).

### 2. What we built around it

**Engines** do what must be exact:

| Engine | What it does |
|---|---|
| Truck rules | compare the three papers: numbers, dates, values, GSTIN check digit, validity of the e-way bill for the distance |
| Extra looks | ask again, one by one and spelled out, for each value that the looks read differently; and look for a number or day at a box with an unusual name |
| Official form | takes the vehicle number and the GSTIN out of the crowded boxes of the government's e-way bill (new, see part 4) |
| Repair (Z3 solver) | finds the smallest correction that would make the papers agree |
| Gate camera (OpenCV) | finds the vehicle in a live camera or a recording and takes its picture |
| Number plate and arrival | compare the plate and the day with the papers |
| Pairing and waiting room | match incoming papers with the right truck |
| Paper sorter | names each incoming page: invoice, e-way bill, lorry receipt, contract, memo and so on |
| Archive and search | full-text search (SQLite), pieces of long documents, the newest circular instead of the one it replaced |
| Contract and price matching | compares each invoice, old ones too, with contracts, price lists and price memos |
| Tables (DuckDB) | calculates over tables on a page and over the purchase books |
| Invoice and GST checks | arithmetic, tax rates, duplicates, a status for every value |
| Books | purchase register, ledger, 15 reports, histories of payments and GST, files for Tally |
| Payment rules | account check, last day to pay, limits, sandbox bank |
| Transport cost | finds the agreed price for a trip or a tonne, works out what the truck costs, and stops a lorry receipt that was paid before |
| Bills to customers | the company's own price list, by trip, tonne or piece: works out amount, GST, number and last day, and stops a lorry receipt that was billed before |
| Sentence check | lets Patram's words through only if every number in them comes from an engine |

**Orchestration.** 15 independent modules, each its own process. The screens join them, and one table of transactions with one ID connects them. A module that stops is started again.

**Our local harness.** It asks Patram, saves every raw answer, runs the rules and scores the result. The tests were fixed before the first reading, and every table can be made again without a key.

**How we talk to Patram.** One gateway holds the key, keeps to the call limit and saves the answers. Behind it can stand the hosted API or Patram's open weights on your own GPU; nothing else changes. The conversation has three steps:

1. **Patram reads.** It copies what is printed and never decides.
2. **An engine works it out.** It compares, calculates and decides.
3. **Patram puts it into words.** If a number is not from the engine, Patram gets the reason and one more try. After that the plain sentences of the engine are shown.

### 3. The result together

After several rounds of testing, new engines + harness + Patram give the table in the [README](README.md#the-process-step-by-step-with-its-results).

More results, each against Patram alone:

| | Patram alone | G2B |
|---|---|---|
| **The 72 newest trucks**, half of the papers with box names that nothing had seen ("Usable up to", "Moved by truck"), at the gate of G2B | 34 right, 17 of 48 let go, 12 of 24 stopped (one way of asking) | **68 right, 0 of 48 let go, 2 of 24 stopped.** The Playground workflow alone, on the same answers: 52 right, 0 let go, 16 stopped |
| [Every truck that ran in the Playground, sent to the application too](suite/playground/LOG.md) (283). Most were seen while we built it, so this shows the same treatment, not fresh accuracy | 141 right, 25 of 176 let go, 62 of 107 stopped | In the Playground, all versions: 257 right, 0 let go, 21 stopped. **In G2B: 280 right, 0 of 176 let go, 1 of 107 stopped** |
| Table questions, right number (26) | 21 | **26** |
| Does the invoice keep to its contract and memos? (42) | 7 | **36** |
| The transport of the last 40 trucks, to the payment | not run | **18 of 18 due paid with the right amount; 0 of 22 others paid** |

### 4. Synthetic papers beside public and real ones

The organisers give no test papers for trucks, and the rules forbid real PAN and bank data. So most of our papers are synthetic, and we looked for public ones to test against:

| Documents | Who made them | Patram alone | G2B |
|---|---|---|---|
| 126 trucks, 378 papers | we, synthetic | 99.2% of values right at the first look; 85 of 126 decisions | 126 of 126 decisions |
| 120 GST invoices | somebody else, public, also synthetic | 69.2% of decisions | 95.0% |
| **3 filled e-way bills** in the official user manual (NIC), with NIC's test entries | **the government's system** | 18 of 26 values right, 8 wrong | first run: 16 accepted and right, 3 accepted and wrong, 7 to a person |
| **4 official circulars** about trucks, 22 pages, Hindi and English | **Indian authorities** | not run | 19 of 24 answers right; 6 of 6 questions without an answer handled; 2 wrong answers shown in 30 at the first run, 3 with the later versions |
| **5 court rulings** about e-way bills | **Allahabad High Court** | 28 of 30 values | 30 of 30 on the same five, after a repair |
| 5 public reports, 20 questions | European Union (ViDoRe V3) | | no better than plain OCR text |

**The official form is clearly harder than ours.** It prints the vehicle, the transport document and a date in one box, and Patram copied the whole box. One of the three pictures is very small; its GSTINs and vehicle number went to a person.
We then built the official-form engine: 17 accepted and right, 2 wrong, 7 to a person. It was made after seeing these three bills, so that is a repair and not a new test. It changes none of the 59,184 saved values of our own papers.

**Phone photos.** Photos taken casually with a phone camera are read well too: 18 photos of our sheets on a laptop screen, tilted and with stripes, gave 124 of 125 values right at the first look and the right answer for 5 of 5 trucks, 3 of them with a problem.

**Not tested yet:** printed papers photographed with a phone, and a full set of real truck papers, with handwriting and stamps. We drew every layout ourselves, four for each paper.

## One delivery, from the truck to the payment

We built innovation and integration in from the start, across all four tracks. **New** = our own addition. **Stronger** = Patram, made reliable by engines and harness. **Joined** = tracks working together.

| | Step | |
|---|---|---|
| 1 | A supplier's truck is about to deliver goods to the factory that bought them. The trip gets one ID, kept until the payment | New |
| 2 | The papers come in by email, a folder or the G2B mobile app | New |
| 3 | G2B sorts the pages and matches them with the right truck; early papers wait in a waiting room | New |
| 4 | Patram reads the three papers; engines check that they are complete and valid: GO, HOLD or PERSON | Stronger |
| 5 | If not GO: the reason, the smallest repair, and what courts and offices say about this mistake | New |
| 6 | If GO: a go-ahead by email to the truck owner, driver, gate guard, purchase desk and others. It is withdrawn if the papers stop passing. The mobile app shows the decision too | New |
| 7 | The truck drives. At the factory the gate camera takes its picture and stores it on your server | New |
| 8 | Patram reads the number plate; engines compare it with the papers. Another truck: HOLD | Stronger |
| 9 | The arrival is recorded and reported | New |
| 10 | Every paper goes into a digital archive. Ask Patram in English or Hindi; the answer names the page. It also searches email, Google Drive and office folders | Joined with Track 2 |
| 11 | News from outside counts too: a new price memo is compared with all invoices, old ones included, and G2B shows which no longer fit. Official circulars can be asked, and court rulings are shown beside a mistake. Give the link of a news report about a truck: Patram reads it, and every truck with the same number gets a note that a person has to look at | Joined with Track 2, New |
| 12 | The invoice is checked against the contract, price memos and GST rules | Stronger, joined with Track 3 |
| 13 | Goods in, goods out and transport are now documented. If the company has other bills and invoices, old or new, they can be brought into G2B too, so that everything ends in one complete set of books. **This is Track 3 on its own:** the invoice comes in by email, folder, app or upload and needs no truck. Patram reads it twice. Engines check the sums, the GST rates and the GSTIN. Every value gets a status: ACCEPT, REVIEW (a person looks and sees the reason) or ABSTAIN (not readable). The invoice gets one decision: APPROVE, FLAG (the invoice itself is wrong) or REVIEW. Patram then puts the result into words. On 632 new invoices 4 of 13,878 values were accepted and wrong; Patram alone: 274 | Stronger, Track 3 |
| 14 | The purchase is entered in the books and checked for duplicates | Joined with Track 4 |
| 15 | Management sees a dashboard, a diary of every trip and 15 reports, and can ask questions in English or Hindi | Stronger, New |
| 16 | Payment for the goods: only for a verified purchase, by hand or automatic within limits you set. Account check, last day to pay for small suppliers, sandbox bank | New |
| 17 | Payment for the transport: Patram reads the lorry receipt and the contract with the transport company; the engine works out the amount for the trip or the tonne, and a person approves. So one purchase has two payment records under the same ID | New |
| 18 | One company, several accounts: a root account above the truck company, the distributor and operations. The first two bill their customers, operations uploads income and expenses; root sees one journal and the cash of the whole company | New |

**What sets G2B apart**

- **It says "I am not sure".** A doubtful value goes to a person, and is never guessed.
- **Clean papers need no person.** Automatic start and automatic payment are switches; both are off until you turn them on.
- **One ID** from the first paper to the payment, so every rupee can be traced to its papers.
- **Your data can stay with you:** Patram's open weights run on your own GPU.
- **Everything can be repeated** without a key or a GPU.

**Note:** during development, payments run only in a sandbox. To use G2B for real payments, it has to be connected to the bank's production API.

## One company, several accounts

Checking before paying is the core of G2B. Around it, each part of the company gets its own account, and one account stands above them:

| Account | What it does |
|---|---|
| **Root** | sees and does everything, makes the other accounts, sees one journal and the cash of the whole company |
| Truck company | bills its customers for each trip or tonne, enters its costs |
| Distributor and warehouse | buys: papers, checks, books, payments; bills its customers by tonne or piece |
| Operations | uploads income and expenses from Excel or CSV, enters the running costs |

- **Prices come from the company's own list**, typed or uploaded, each with its first and last day. For a trip, Patram reads the lorry receipt twice, and the engine works out the bill.
- **Every part writes into one journal.** The report "Money of the company" shows the cash and bank of each part and of all together, and checks the total against the journal.
- **Money goes out through the payment checks:** goods and transport end in the same payment step. Approving and paying need a right that root gives.
- **The server checks the rights at every request.** What an account may not see is refused, not only hidden from its menu.

## The Indian rules behind the papers and reports

| Paper or report in G2B | Rule or form |
|---|---|
| Invoice and e-way bill travel with the truck | [CGST Rules 2017](https://cbic-gst.gov.in/pdf/01012020-CGST-Rules-2017-Part-A-Rules.pdf), rule 138A |
| Lorry receipt (goods receipt of the carrier) | [Carriage by Road Act 2007, section 9](https://www.advocatekhoj.com/library/bareacts/carriagebyroadact/9.php) |
| Books and journal | [CGST Act 2017](https://taxinformation.cbic.gov.in/content/html/tax_repository/gst/acts/2017_CGST_act/documents/Central_Goods_and_Services_Tax_Act__2017_28-September-2022.html), section 35; rule 56 |
| GSTR-1, sales of the month | section 37; rule 59 |
| GSTR-3B, monthly return | section 39; rule 61 |
| GSTR-9, yearly return | section 44; rule 80 |
| Income tax of a small business, figures for ITR-4 | [Income-tax Act 2025, section 58](https://taxguru.in/income-tax/presumptive-taxation-residents-1961-act-via-a-vis-2025-act.html), since 1 April 2026; before that section 44AD. Our layout is the form for assessment year 2026-27 |
| Profit and loss, balance sheet | [format of the ICAI for businesses that are not companies](https://resource.cdn.icai.org/82154bos66211-cp7-annexure.pdf) |
| Statements for a bank loan | [common loan form up to 2 crore rupees](https://centralbank.bank.in/sites/default/files/Common_loan_appln_upto_rs_2_crore.pdf); working capital by the [turnover method of the RBI](https://rbi.org.in/scripts/FAQView.aspx?Id=84) |

These reports are drafts. G2B files nothing, and no accountant, bank or tax office has checked them. We read the rule numbers in the official rules of 1 January 2020 and the Act as of 28 September 2022; check later changes before you file.

## Results of Track 1

First run of each new truck in the Playground itself, 25 and 26 December 2026, with `workflow4.json`, an older version, on papers in one layout. For the version we submit, on other layouts, see the [README of Track 1](track1/dispatch/README.md#in-the-playground-itself):

| Set | Right decision | Problem trucks let go | Clean trucks stopped |
|---|---|---|---|
| `seven`: wrong numbers, dates, values, altered papers, bad scans | 42 of 42 | 0 of 26 | 0 of 16 |
| `gaps`: missing papers, blank sheets, wrong order | 18 of 18 | 0 of 16 | 0 of 2 |
| `pack`: the 15 trucks to try yourself | 14 of 15 | 0 of 10 | 1 of 5 |

What each part adds, on the same 126 new trucks through the API (all results of this track with one command: `python track1/dispatch/evaluate.py`):

| | Right decision | Problem trucks let go | Clean trucks stopped |
|---|---|---|---|
| Patram decides alone | 48 (38.1%) | 78 of 78 | 0 of 48 |
| One look + rules | 116 (92.1%) | 0 of 78 | 4 of 48 |
| Two looks + rules | 117 (92.9%) | 0 of 78 | 8 of 48 |
| Three looks + rules | 125 (99.2%) | 0 of 78 | 1 of 48 |
| **Three looks + the codes alone + rules** (`workflow4.json`) | **126 (100%)** | **0 of 78** | **0 of 48** |

The rules bring the safety. The extra looks bring the clean trucks through.

**The one miss:** `pack_01` is clean, but in the Playground Patram did not read all 12 digits of a clearly printed number, so the truck went to a person. A second run gave the same. `workflow5.json` had all 15 right there; `workflow6.json` missed the same truck again, and again it went to a person.

More: [README of Track 1](track1/dispatch/README.md). All tests, older versions and their mistakes: [HISTORY](track1/dispatch/HISTORY.md).

## All four tracks

One idea everywhere: **Patram copies what is printed, code does every check and calculation, and a value nobody can be sure of goes to a person.**

| Track | Folder | What it does | Main result on pages not used for building |
|---|---|---|---|
| 1 Playground | [`track1/dispatch`](track1/dispatch/README.md) | invoice + e-way bill + lorry receipt: may the truck leave? | see above |
| 2 Documents | [`track2`](track2/README.md) | answers questions about circulars and names the page | wrong answers shown fall from 28% (plain OCR text) to 6%, with the right page cited; 72% of 80 answerable questions right, against 52%. Newest system on 66 new, harder questions, many with rules or in Hindi: 54 right and 1 wrong shown, the system before it 49 and 7. On 66 questions of a public benchmark, clean and worn pages: no gain over OCR. On four real circulars about trucks, two of them with Hindi pages: 19 of 24 right, 2 wrong answers shown in 30 at the first run, 3 with the later versions |
| 3 Zero silent errors | [`track3`](track3/README.md) | GST invoice: approve, flag or review, a status for every value | 400 new invoices on 26 and 27 December: 2 of 212 wrong ones approved, 176 of 188 correct ones approved without a person, 8 of 9,549 values accepted and wrong (Patram alone: 589). All 1,060 invoices so far: 3 of 430 wrong ones approved |
| 4 Built for Bharat | [`track4`](track4/README.md) | supplier bills to a purchase register for a small shop | a wrong value got through on 7 of 288 new bills, 5 of them among the 60 in Hindi; Patram alone: 87. After a repair, on 60 newer Hindi bills: 4, where the older version let 10 through. All 73 faulty bills were stopped, 185 of 215 correct ones needed nobody. On one Tesla T4 in 4-bit: 1.8 pages a minute, 280 INR for 1,000 pages, measured before the latest version, which asks more |

### The same three steps in every track

**Patram reads, an engine works it out, Patram puts the result into words.** (For the plain entry of a bill into the books the program words the result; the page always says who did.) Code lets the words through only if every number in them comes
from the engine. If not, Patram gets one more try with the reason; after that the plain sentences of the engine are shown.

| Track | Patram reads | The engine works it out | Patram answers | On new cases, run once after freezing | Patram alone, same input |
|---|---|---|---|---|---|
| 1 | the three papers | rules decide; in the application Z3 finds the cheapest repair of the papers | a note for the gate | the wrong value named 19 of 19; a false statement in 0 of 42 notes | 9 of 19; 10 of 42 |
| 2 | question and pages | DuckDB calculates over the table on the page | the answer with its page | the number is right in 26 of 26 table questions; one answer has a wrong unit | 21 of 26 |
| 3 | the invoice | GST and arithmetic rules | reviews, corrects or rejects | see the table above | |
| 4 | the bills, then a question about them | DuckDB over the purchase register | the answer in English or Hindi | 62 of 65 right (95.4%) | 16 of 65 |

These are the second clean runs for Tracks 2 and 4. The first ones, before repairs, gave 40 of 51 (Track 2, with 6 wrong answers shown) and 49 of 65
(Track 4). Their mistakes were used to repair the program, so new questions were written for the numbers above. The checker that accepts the
notes of Track 1 also counts their mistakes, so we read all 26 notes that are not a plain GO ourselves: none is false, one leaves out the second half of a repair.
The shared code is in [`engines`](engines/__init__.py).

## G2B, the application

[`suite`](suite/README.md) is the program behind the [steps above](#one-delivery-from-the-truck-to-the-payment). Two tests of it:

- **The whole way:** three runs of 40 new drawn trucks (24, 26 and 27 December), from the picture of the truck to the answer of a sandbox bank. All 120 ended as they should, with a simulated person where the program asked for one; 0 of 54 problem purchases were paid. The third run also paid the transport: 18 of 18 that were due, with the right amount, and none of the 22 others.
- **Truck papers in the application:** the 12 looks of `workflow6.json`, and each doubtful value asked again, alone. 497 of 504 trucks right (98.6%), 0 of 312 problem trucks let go, 3 of 192 clean trucks stopped, with 1.2 extra questions for each truck. An older reader had seen these trucks once (492 right); a repair for one of the misses, made on 28 December, left the count the same.

**How to use G2B**, from the first setting to a finished purchase in the report: [`WALKTHROUGH.md`](WALKTHROUGH.md).

## Repeat the results

Every raw answer of Patram is saved, so the tables can be made again without the model. Each track README has the command to read the pages again.
On 26 December 2026 we ran all of these that existed then without a key and none failed; those of `workflow6.json`, `workflow7.json` and the later sets ran on 27 and 28 December. We compared the numbers of Track 1 with the tables again; those of the other tracks were compared on 24 and 25 December.
`track2/evaluate.py` takes one to two minutes, the tests about four, the others a few seconds. One test file is skipped: it belongs to the first design and needs `requirements.txt`.

```bash
# Track 1
python track1/dispatch/run_cases.py --set layouts2 --flow workflow6.json --from-cache
python track1/dispatch/score_playground.py --set layouts2 --version 6
python track1/dispatch/run_cases.py --set layouts --flow workflow5.json --from-cache
python track1/dispatch/run_cases.py --set six --flow workflow5.json --from-cache
python track1/dispatch/baseline.py --set layouts six
python track1/dispatch/run_cases.py --set six --flow workflow4.json --from-cache
python track1/dispatch/run_cases.py --set gaps --flow workflow4.json --from-cache
python track1/dispatch/run_cases.py --set pack --flow workflow4.json --from-cache
python track1/dispatch/score_playground.py --set seven
python track1/dispatch/score_playground.py --set gaps
python track1/dispatch/score_playground.py --set pack
python track1/dispatch/stages.py
python track1/dispatch/make_hidden.py --from-cache     # right papers and spoiled papers
python track1/dispatch/timing.py
python track1/dispatch/run_cases.py --set five --flow workflow3.json --from-cache
python track1/dispatch/run_cases.py --set final --from-cache
python track1/dispatch/explain.py --set notes --from-cache
python track1/dispatch/gate_test.py --set big
python track1/dispatch/official_bills.py              # the three official e-way bills

# Track 2
python track2/evaluate.py                            # all tables of Track 2 in one command

# Track 3
python track3/evaluate.py                            # all 18 sets of Track 3, each with the version frozen for it
python track3/compare_open.py

# Track 4
python track4/run_track4.py --version 5 --own         # the 288 new bills
python track4/run_track4.py --version 6 --own         # the 60 newest Hindi bills
python track4/run_track4.py --version 1
python track4/run_ask.py --set final --from-cache      # 64 of 65: two repairs came after the first run (62), which is kept

# The application
python suite/flow_test.py --log final
python suite/flow_test.py --log second
python suite/flow_test.py --log third                 # with the payment of the transport
python track4/crosscheck.py                           # needs beancount==3.2.3
python track4/crosscheck_tax.py                       # the tax returns and bank forms, worked out a second time
python suite/check_walkthrough.py                     # needs Chrome and websockets
python suite/measure_kinds.py
python suite/measure_cctv.py
python suite/measure_waiting.py
python suite/measure_archive.py --split final --from-cache
python suite/measure_find.py
python suite/measure_chunks.py
python suite/measure_freight.py
python suite/news.py --count                          # truck numbers in real news reports

python -m pytest -q tests track2 track4
```

## Self-hosting

Patram 1.5 weights are gated on Hugging Face: ask for access, then set `HF_TOKEN`. In 4-bit one T4 (16 GB) is enough and nothing was lost on 36 bills ([Track 4](track4/README.md)). The open weights gave the same values as the hosted API on
all 193 values of 10 invoices, and the same decision for all 10 trucks we compared (`python track3/compare_open.py`). BF16 needs 20 GB+ of GPU memory; on two T4 use
`--dtype float16`. With vLLM: `vllm serve bharatgenai/Patram1.5-7B --dtype half --tensor-parallel-size 2`, then
`--base-url http://localhost:8000/v1`. Hosted API: key in `PATRAM_API_KEY` or the file `suite/data/keys/PATRAM_API_KEY`; the model was renamed once, so use `--model auto`.

## Known limits

- **Mostly synthetic papers.** The public and real documents we tested are listed [above](#4-synthetic-papers-beside-public-and-real-ones): few, and none of them is a full set of truck papers. We have not tested real handwritten or crumpled papers.
- **Track 1 is not never wrong.** On the 210 older trucks it was built on, 6 decisions are still wrong; none of them lets a problem truck go.
- **No users yet.** We have not interviewed users. By hand, one person of our team needed about 4 minutes for a paper and 10 to 12 for the three papers of a truck; a clerk may differ.
- **Pictures of trucks** are stored on the computer that runs G2B. The program does not upload them to a cloud.
- **Transport payment is new and little tested:** one run of 40 trucks to the sandbox bank (all right), and before it 60 drawn lorry receipts that gave 58 right answers and no wrong payment; 2 good ones went to a person because the route was read in two ways. Patram's first look with the same rules got all 60, so the second look brought nothing here. The amount on the transport company's own bill is typed by a person, the weight is the one printed on the lorry receipt, and GST on transport is not worked out.
- **The accounts for a truck company, a distributor and operations are new:** they have our own tests with invented figures and no user yet. Uploaded income and expenses are money that has already moved; money still to be paid goes through the checks before payment. GST on transport that the customer has to pay to the state (reverse charge) is not worked out. For these bills we tried the reading of the lorry receipt only with saved answers of Patram. One installation serves one company.
- **Unit prices only:** the contract check of goods compares prices for one unit before tax. Discounts, freight printed on the supplier's invoice and quantity scales are not compared.
- **Speed:** on one Tesla T4 a bill takes about half a minute (Track 4, 4-bit). The CORD-v2 benchmark (Track 3) has not run yet.
- **Track 2:** right answers were measured on 29 synthetic documents we wrote ourselves. On public reports (ViDoRe V3 sample, 66 answers, clean and worn pages) Patram is not shown to be better than OCR. On 66 hard questions 54 are right, 1 answer shown is wrong and 11 get none; one run on questions we wrote ourselves. The first try of this system had brought nothing on 70 other questions.
- **Track 3:** two wrong invoices of 212 got through the last tests; in both the check digit of the GSTIN was a look-alike (5 for S, O for 0). Large amounts that touch the line of a narrow column were misread on 2 of 28 correct invoices with discounts.
- The first design, with beam problems, table engines and its own `run_eval.py`, is in [`patram_orch`](patram_orch/README.md); no result is claimed for it.
- `track1/README.md` describes an invoice approval workflow. The rules forbid that process for Track 1; it stays because Tracks 3 and 4 use its rules.

## What two testers found

On 28 December 2026 two AI agents led ten purchases from the order to the payment in the online application and then read the demo as a jury would. All ten ended as planned. What they found, and what became of it:

| Found | Now |
|---|---|
| After a change from the company to the demo, the browser showed kept pictures of the other company. The server had sent the right ones | The browser asks for every picture again |
| A purchase that breaks its order was listed as "Ready" on the dashboard and in the report, although its payment was locked | It is "On hold" in every list, with the reason |
| The diary of the sample purchases said "paid" before "the goods may be received" | Noted in the right order |
| The payment card of the test results answered another question (25 of 30) | It says 0 of 54 problem purchases paid |
| A sample company lives on 18 December, but its diary showed the real date | One calendar, and a line at the top says so |
| The sample accounts showed a large loss, because goods that had just come were not counted as stock | They are counted |
| A role without the right to a step read "This module is not running" | "This step is not part of your role" |
| The page for a new vendor was empty when it was opened from an order; two vendors with one name and two GSTINs got no remark | Filled in from the order; a remark |

Still open: a wrong day of arrival cannot be corrected, only received with a reason or handed in again. Payment terms printed on an order do not set the last day to pay: a person enters agreed days at the vendor. The purchase register counts credit that section 17(5) does not allow; the GST report takes it out. Long texts stay English in the Hindi view.
