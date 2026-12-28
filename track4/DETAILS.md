# Track 4 in detail

The short version is in [`README.md`](README.md). The tables here belong to versions 1 to 4; versions 5 and 6 are in the README.

## Who it is for

Small shops under the regular GST scheme, such as a kirana, and the part-time accountant who files their returns.

- India has 1,48,70,332 normal GST taxpayers and 76.9% of all active GST taxpayers are proprietorships
  (30 June 2026, [GSTN, nine years of GST, page 3](https://tutorial.gst.gov.in/offlineutilities/gst_statistics/9YearsReport.pdf)).
- Input tax credit is allowed only if the supplier reported the bill and it appears in the buyer's GSTR-2B
  ([CBIC circular 193, paragraph 5](https://www.gstcouncil.gov.in/sites/default/files/2024-06/circular-cgst-193.pdf)).
  So somebody has to compare the paper bills with GSTR-2B. A wrong character in a GSTIN or bill number breaks that match.
- India had roughly 13 million kirana stores in 2021
  ([Cornell, 2026](https://business.cornell.edu/centers/2026/05/13/indias-digital-pull-revolution/)). Many are not registered
  for GST or are in the composition scheme; those cannot claim credit and are not the users of this product.

We found no survey of how many shops still type their purchase bills by hand, and we have not yet interviewed users.

## How it uses Patram

1. **One short reading of the page.** Patram returns only what the register needs, plus amount and GST rate of every item
   (element parsing of the item table, whatever its layout). It is told to copy and never to calculate, and to name values it cannot read.
2. **A second look at the enlarged header**, for bill number, date, names and buyer GSTIN, which no arithmetic can check.
3. **Checks in code**: GSTIN check digit; items = taxable value; taxable value + tax + round-off = total; tax = rates x items; legal
   rate on that date; CGST+SGST or IGST by state; date.
4. **One more question only where a check fails**: the totals block line by line, the item table alone, or enlarged parts of the header for a GSTIN.
5. **Quantity x price of every row**, read once more on its own. A row that does not fit is asked for again, in other words; if both looks agree, the seller's sum is wrong and the bill is stopped.
6. **Bill numbers with a likely mix-up** (T1-1931 or TI-1931?) go to a person, because no sum can prove them.

A field is accepted if a check proves it or two looks agree. Otherwise a person sees it with the reason and the other value
that was seen. A new grand total is never taken over by itself, so an error printed on the bill is not repaired away.

Difference to Track 3 (`track3/`): that pipeline reads each page twice in full, with a review by Patram, and serves invoice approval. This
one is for a shopkeeper, keeps only the register fields, and needs fewer calls. It shares the GST rules and helper functions through one file, `engine.py`.

Credit is put **on hold**, not claimed, if the supplier GSTIN is not valid, the tax type or amount is wrong, the buyer GSTIN is missing or
belongs to somebody else, the page is not a tax invoice, the bill is a duplicate, or the last day for the claim (30 November after the financial year) has passed.

## Results

```bash
python track4/run_track4.py                 # the new tables, from saved answers: no key, no GPU, no download
python track4/run_track4.py --version 1     # the tables of the version before it
```

**228 new bills, each read once on 25 December 2026 after the code was frozen** (`results/frozen_lines.txt`): 120 public ones, 60 of our own and 48 of our own with several GST rates.
53 of our 108 bills have a printed error or an unreadable part. "Patram alone" is the same first answer with every value taken over.

| | 120 public: Patram alone | this product | 60 own: Patram alone | this product | 48 with several rates: Patram alone | this product |
|---|---|---|---|---|---|---|
| Wrong value accepted, share of all fields | 3.2% | **0.07%** (1 of 1,440) | 2.9% | **0** of 720 | 3.3% | **0** of 576 |
| Bills with a wrong accepted value | 39 (24-42%) | **1** (0-4.6%) | 12 (11-32%) | **0** (0-6.0%) | 12 (14-40%) | **0** (0-7.4%) |
| Fields accepted without a person | 100% | 97.3% | 99.9% | 93.3% | 100% | 95.7% |
| Fields a person must look at, per bill | 0.00 | 0.33 | 0.02 | 0.80 | 0.00 | 0.52 |
| Faulty bills stopped for a person | | none among them | does not check | **29 of 29** | does not check | **24 of 24** |
| Correct bills through without a person | | 89 of 120 | | 29 of 31 | | 24 of 24 |
| Patram calls per bill | 1 | 3.87 | 1 | 4.08 | 1 | 4.02 |

- **All together: 1 of 2,736 fields and 1 of 228 bills; Patram alone 63 bills.** Brackets: 95% intervals over whole bills.
- **The one that got through:** on a handwritten-style photo two looks read IGST 7,436.82 instead of 7,496.82. The bill was stopped, because its total did not add up, but the page marked the total and not
  the tax. Now the tax is marked too (`--version 3`, used in the app). On these 228 bills that gives 0 and marks one field more; it was made after seeing them, so it is no test result.
- **The new checks cost about one call a bill** (4.0 instead of 2.9) and found all 7 bills with a wrong quantity x price; the version before let 2 such bills through.
- Patram alone gets a GSTIN wrong on 39 of the 120 public bills. No sum on the bill can show that; the check digit does.

### Bills with Hindi on them

40 more bills of our own, read once on 26 December 2026 after the code was frozen (`results/frozen_hindi.txt`): labels, names and goods in Hindi, or in both languages, on printed bills, till slips and
bill books filled in with a handwriting font. 8 of them print dates and amounts with Devanagari digits. `python track4/run_track4.py` prints the table from saved answers.

| | Patram alone | this product |
|---|---|---|
| Bills with a wrong accepted value | 28 of 40 | **3 of 40** (95%: 1.6-20.4%) |
| Fields right before a person looks | 76.7% | 86.2% |
| Wrong value accepted, share of all fields | 22.5% | 0.8% |
| Faulty bills stopped for a person | does not check | **13 of 13** |
| Correct bills through without a person | | 8 of 27 |
| Fields a person must look at, per bill | 0.10 | 2.60 (7.12 with Devanagari digits, 1.47 without) |

- **Hindi is clearly weaker than English.** The three that got through: seller and buyer GSTIN changed places in every look (the app stops this bill if the shop has entered its own GSTIN), a wrong buyer GSTIN,
  and a wrong SGST. They are not repaired; the table is the first and only run.
- A page with Hindi letters gets one more question: who is the seller and who is the buyer. If a sum fails on a page with Devanagari digits, the amounts go to a person.

### The version before it

Without quantity x price and without the check of bill numbers, on other pages. Test pages, not used while writing the prompts and checks: 184 public bills in four layouts (all correct; 31 handwritten-style, 37 thermal;
67 clean files, 57 scans, 60 phone photos) and 60 bills of our own, 29 of them with a printed error or an unreadable part. 12 fields per bill.
"Patram alone" is the same first answer with every value taken over.

| | 184 public bills: Patram alone | this product | 60 own bills: Patram alone | this product |
|---|---|---|---|---|
| Wrong value accepted, share of all fields | 4.0% (3.3-4.9) | **0.05%** (1 of 2,208) | 1.9% (0.6-3.9) | **0** of 720 |
| Bills with a wrong accepted value | 69 (30.5-44.9%) | **1** (0.0-3.0%) | 9 (7.1-26.6%) | **0** (0-6.0%) |
| Fields accepted without a person | 99.5% | 96.3% | 99.7% | 93.8% |
| Fields a person must look at, per bill | 0.07 | 0.44 (0.29-0.64) | 0.03 | 0.75 (0.45-1.10) |
| Patram calls per bill | 1 | 2.95 | 1 | 2.92 |

Brackets: 95% intervals over whole bills.

Accuracy per field on the 184 public bills. "Right" is the value offered, before a person looks at it.

| Field | Patram alone: right | wrong and accepted | this product: right | wrong and accepted | sent to a person |
|---|---|---|---|---|---|
| Supplier name | 99.5% | 0.0% | 99.5% | 0.0% | 0.5% |
| Supplier GSTIN | 75.0% | 24.5% | 89.7% | 0.0% | 10.3% |
| Buyer GSTIN | 81.5% | 17.9% | 92.4% | 0.0% | 7.6% |
| Bill number | 97.8% | 1.6% | 97.8% | 0.5% | 2.2% |
| Bill date | 98.9% | 0.5% | 98.9% | 0.0% | 1.1% |
| Place of supply | 99.5% | 0.0% | 99.5% | 0.0% | 0.5% |
| Taxable value | 99.5% | 0.0% | 100.0% | 0.0% | 14.1% |
| CGST | 98.9% | 0.5% | 99.5% | 0.0% | 3.3% |
| SGST | 98.9% | 0.5% | 100.0% | 0.0% | 1.1% |
| IGST | 98.4% | 1.1% | 100.0% | 0.0% | 1.1% |
| Round-off | 97.8% | 1.6% | 99.5% | 0.0% | 1.1% |
| Bill total | 99.5% | 0.0% | 100.0% | 0.0% | 1.1% |

What the numbers say:

- **The GSTIN is the weak spot.** Patram alone gets the supplier GSTIN wrong on a quarter of the public bills (O and 0, I and 1, Z and 2). The check digit finds these.
- **One error got through**: bill number TI-1931 on a handwritten-style photo was read twice as T1-1931. Such numbers now go to a person.
- **Straight through**: 133 of the 184 public bills needed nobody. Taxable value is sent to a person on 14% of the public bills although it was right every time, because
  Patram misread an item row and the sum did not fit. This is the largest remaining cost for the user.
- **Faulty bills**: 27 of 29 were stopped. The two missed ones have a wrong quantity x rate, which that version did not check.
- **Register**: after a person settles the fields in doubt and corrects the item rows of 29 bills that could not be split by rate, 183 of 184 public bills and all 248 month x rate
  totals are right. With Patram alone, 102 of 184 bills are right.
- **Work, an estimate**: with assumed times per action (`WORK` in `run_track4.py`: 7 s to type a field, 4 s to confirm, 10 s to correct, 30 s to correct item rows, 12 s to open
  a bill, 14 s to photograph and glance at it), 100 public bills take about 36 minutes instead of 160. With every assumption at its worst for the app it is 69 against 93 minutes.
- **Track 3 pipeline** on the same 184 bills (saved run of 23 Dec 2026, scored with today's code): 0.4% wrong and accepted, 2.15 fields per bill to a person, 6.3 calls. Both answer lengths and calls are
  about half here (1,130 against 2,339 characters per bill). That suggests lower GPU cost; Track 3 was not measured that way.

Prompts and checks were written on 52 other pages (`public_dev`, 40 pages of `fresh`) and frozen before the test pages were read (`results/frozen_before_test.txt`). After the
test one change was made: Patram's own mark `<ILLEGIBLE...>` now counts as "not read". It moved one bill of the 60 and none of the 184; the results of the frozen code are in `results/frozen_code_*.txt`.

### Ask the register, and messages about a bill

A question in English or Hindi ("How much credit is on hold?") becomes an order that Patram writes, **DuckDB** executes it on the register, and Patram writes the sentence (`ask_books.py`).
Code checks that the month, supplier and bill of the question are in the order and that every number in the sentence comes from the engine. Questions about sales, stock or payments
are refused, because the register does not hold them. `python track4/run_ask.py --set final`:

| 65 questions | right | wrong | no answer |
|---|---|---|---|
| Patram alone, with the register as text | 16 (24.6%) | 21 | 28 |
| **Patram, engine, Patram** | **62 (95.4%)** | 3 | 0 |

New bills and new wordings, run once after freezing. One of the 3 is a scorer artefact ("One invoice" instead of "1"); it is still counted as wrong. The other two took "before tax" as the bill total and were repaired
afterwards (then 64 of 65; the first run is kept in `results/ask_final_first_run.json`). An earlier set of 65 gave 49 right (75.4%); its mistakes were used for repairs, which is why this new set was written. This test starts from correct register values: it measures
the question step only. The word list that refuses other subjects was written by us and will not know every one.

For a bill on hold, "Write a message" gives a text to the supplier (what is wrong, please send a corrected invoice) or a note for the owner. We read 14 such texts by eye; there is no score for them. Nothing is sent.

## Speed and cost on a stated GPU

Measured on 25 December 2026 on Kaggle (Tesla T4, 16 GB) with the open weights `bharatgenai/Patram1.5-7B`: the same 36 public bills with every precision, one page at a time.

| | FP16, 2 x T4 | 8-bit, 1 x T4 | **4-bit (NF4), 1 x T4** |
|---|---|---|---|
| Right values | 97.9% | 97.7% | **98.1%** |
| Wrong values accepted | 0 of 432 | 0 of 432 | **0 of 432** |
| Pages per minute | 1.66 | 1.26 | **1.78** |
| Response time for a page: median / 95th percentile | 30.7 / 68.9 s | 40.6 / 87.7 s | **28.0 / 61.9 s** |
| Cost of 1,000 pages, GPU always busy | 604 INR | 398 INR | **280 INR** |
| Cost of 1,000 pages, GPU busy a quarter of the time | 2,416 INR | 1,591 INR | **1,122 INR** |
| Weights | 15.5 GB | 9.0 GB | **5.8 GB** |

- **We choose 4-bit.** It needs one card instead of two, costs less than half and is not less accurate here: compared bill by bill with FP16 the difference is +0.2 points (95%: 0.0 to +0.7), which is one value.
  Only the language model is quantised; the part that sees the picture stays in FP16. 8-bit is slower than both.
- **What it means for a shop:** 300 bills a month cost about 84 INR of GPU time if the card is shared and always busy, and about 340 INR if it is busy a quarter of the time.
- **Reading several pages at once helps little on this card.** Four pages did not fit, two did: on the same bills 4-bit went from 35 to 34 s a page, FP16 from 37 to 33 and 8-bit from 54 to 43. Those runs stopped at the
  time limit after 14 to 32 bills.
- **Measured before the last change of the same day.** The check of quantity x price asks about one more question a bill, so today's app needs more: by the average time of a question (11.5 s in 4-bit) about 45 s a page and 370 INR. That
  is an estimate; it will be measured in the next GPU run.
- 28 seconds is slow at a counter. Bills are read in the background, and a faster GPU was not measured.
- **The app now asks the questions that every bill needs at the same time.** On the hosted API the median wait for 10 bills was 4.8 s instead of 6.2 s, the longest 8.5 s instead of 10.6 s (`measure_wait.py`, 26 December 2026, `results/wait_hosted.json`). It is a shared server: these are waiting times, not the speed of a GPU, and they do not lower the cost of a page.

`python track4/bench_gpu.py --report --out track4/results` prints the table from the saved runs. To measure again:

```bash
pip install -q -r requirements.txt bitsandbytes==0.51.0          # on Kaggle: GPU T4 x2, internet on, secret HF_TOKEN
python track3/get_public.py && python track3/convert_public.py
python track4/bench_gpu.py --max-hours 3 --batch 4       # FP16, 8-bit, 4-bit on the same 36 bills
```

It reports accuracy, silent errors, seconds per page, pages per minute, response time (median and 95th percentile), and peak memory, and it
continues after an interruption. Its logic is also tested with a fake model (`--fake`).

Cost of 1,000 pages = price per GPU hour x number of GPUs x seconds per page x 1,000 / 3,600, for a GPU that is always busy and for one
that is busy a quarter of the time. Only the GPU that was measured gets a cost. Prices without tax, read on 23 December 2026:

| GPU | Price per hour | Source |
|---|---|---|
| T4 16 GB | 30 INR | [E2E Networks, India](https://www.e2enetworks.com/pricing.md) |
| L4 24 GB | 49 INR | [E2E Networks, India](https://www.e2enetworks.com/pricing.md) |
| A30 24 GB | 90 INR | [E2E Networks, India](https://www.e2enetworks.com/pricing.md) |
| A10G 24 GB | 1.208 USD (AWS g5.xlarge, Mumbai) | [doit.com, a price-tracking site](https://www.doit.com/compute/spot/ap-south-1/g5.xlarge) |

FP16 needs two T4 cards (the weights alone are 15.5 GB); 8-bit and 4-bit ran on one.

## Limits

- **All test bills are synthetic.** The handwritten bills use a handwriting font. Real, crumpled or handwritten bills are not tested.
- **Hindi bills need a person far more often**: with version 4 a wrong value got through on 3 of 40.
- **The statements are drafts.** They follow the published forms, but no accountant, bank or tax office has checked them. Nothing is filed. They are as complete as what the shop enters: sales and expenses are typed or uploaded.
- Working time is an estimate from assumed seconds per action, not a test with people.
- Mixed bills whose items show no GST rate cannot be split by rate; a person enters the rows.
- GSTR-2B is not read; the CSV is made for the comparison by hand or in a spreadsheet. Blocked credits (section 17(5)) and reverse charge are not
  recognised. The register helps the accountant; it is not tax advice.
- The Tally files follow [Tally's sample XML](https://help.tallysolutions.com/sample-xml/) and every voucher adds up to zero, but no real TallyPrime has imported them yet.
  Import the ledgers first.
- This page alone listens only on its own computer. From a phone, bills come in through the G2B app ([`suite`](../suite/README.md)), which we have not yet tried on a real phone.
- The Hindi interface text has not been checked by a native speaker.

## From the bills to the accounts

In the application G2B every confirmed bill becomes one entry in a table with debit and credit (`ledger.py`), next to payments, sales, expenses, loans and stock counts. All statements are worked out from this one table (`reports.py`), by code, not by Patram:

| Group | Statements | Form followed |
|---|---|---|
| Business accounts | all entries, trial balance, profit and loss, balance sheet, bills to pay, customers who owe | [ICAI format for non-corporate entities](https://resource.cdn.icai.org/82154bos66211-cp7-annexure.pdf) |
| For the bank | past performance for a loan, working capital (CMA, 20% turnover method), stock statement with drawing power | [common loan form up to 2 crore](https://centralbank.bank.in/sites/default/files/Common_loan_appln_upto_rs_2_crore.pdf), [RBI on the turnover method](https://rbi.org.in/scripts/FAQView.aspx?Id=84) |
| For tax | GSTR-3B and GSTR-1 by month, GSTR-9 by year, figures for ITR-4 | the tables of these forms |

Each one goes out as CSV, Excel or on paper. A figure the books do not hold is written as "not available", never as zero. Patram writes only the sentences of the letter to the bank; the program lists the figures below them and refuses a text with a number in it.

## Files

`bills.py` questions and checks, `books.py` credit, duplicates, register, exports, `app.py` + `static/` the app, `store.py` SQLite and the log of
corrections, `readers.py` where answers come from, `engine.py` link to the shared code, `collect.py` asks the hosted Patram, `run_track4.py` evaluation,
`bench_gpu.py` GPU benchmark, `measure_wait.py` waiting time, `make_demo.py` sample bills, `make_hindi.py` Hindi test bills, `make_photo.py` bills to photograph,
`ledger.py` + `reports.py` double entry and statements, `crosscheck.py` compares them with Beancount, `crosscheck_tax.py` works out the tax and bank forms a second time. Tests: `python -m pytest -q track4/tests`.

Public pages: [Divya52/indian-gst-invoices](https://huggingface.co/datasets/Divya52/indian-gst-invoices), CC BY 4.0; labels in `answers/cases_public*.jsonl` are
converted from it.
