# Purchase bills to books (Track 4, Built for Bharat)

A shop owner photographs a stack of supplier bills. Patram 1.5 copies the values, code checks them, and a person looks only at the fields in doubt, next to the picture.
Out come a purchase register with input tax credit, a warning for bills entered twice, files for Excel and Tally, and a set of books.

**For whom:** small shops under the regular GST scheme and the part-time accountant who files their returns. India has 1,48,70,332 normal GST taxpayers and 76.9% of all active ones are proprietorships
([GSTN, June 2026](https://tutorial.gst.gov.in/offlineutilities/gst_statistics/9YearsReport.pdf)). Credit is allowed only if the bill matches the supplier's return
([CBIC circular 193](https://www.gstcouncil.gov.in/sites/default/files/2024-06/circular-cgst-193.pdf)), so one wrong sign in a GSTIN or bill number costs money.

## Result

288 new bills, each read once after the code was frozen on 26 December 2026 (`results/frozen_v5.txt`). The shop has entered its own GSTIN, as the app asks:

| Bills | Patram alone: bills with a wrong value | This product: bills with a wrong accepted value | Faulty bills stopped | Correct bills through without a person | Fields accepted | Questions a bill |
|---|---|---|---|---|---|---|
| 120 public | 29 | **2** | none among them | 107 of 120 | 98.6% | 3.8 |
| 60 our own, damaged | 13 | **0** | 29 of 29 | 31 of 31 | 92.5% | 4.6 |
| 48 our own, several GST rates | 5 | **0** | 24 of 24 | 23 of 24 | 94.6% | 4.9 |
| 60 in Hindi or both languages | 40 | **5** | 20 of 20 | 24 of 40 | 83.5% | 7.7 |
| **Together: 288** | 87 | **7** | 73 of 73 | 185 of 215 | | |

8 of 3,456 fields were accepted and wrong. "Patram alone" is the same first reading with every value taken over.
Without the shop's GSTIN the result is the same: a wrong value on 7 bills. 5 of them are Hindi bills.

**Hindi bills, repaired and tested again.** Patram makes most of its mistakes on Hindi bills when it turns Devanagari digits (० to ९) into 0 to 9. Version 6 asks it to copy them as they are printed. If a sum fails, code puts the looks together digit by digit and
takes the one reading that fits every sum on the bill. 60 new Hindi bills, with shops never used before, read once on 27 December 2026 after the freeze (`results/frozen_v6.txt`):

| The same 60 bills | Patram alone | Version 5 | **Version 6** |
|---|---|---|---|
| Bills with a wrong accepted value | 35 | 10 | **4** (95%: 1.8-16.2%) |
| Wrong amounts accepted | 86 | 2 | **0** |
| Faulty bills stopped | does not check | 20 of 20 | **20 of 20** |
| Correct bills through without a person | | 25 of 40 | 24 of 40 |

The four: two dates and two shop names with one sign missing. One of the dates was right in version 5 and spoilt by the new question. The app now uses version 7, where two looks against two go to a person. On these bills that gives 3, but it was made after seeing them, so it is no test result.

## Speed and cost on one Tesla T4 (16 GB), open weights

| | FP16, 2 cards | 8-bit | **4-bit (our choice)** |
|---|---|---|---|
| Right values, 36 public bills | 97.9% | 97.7% | **98.1%** |
| Pages per minute | 1.66 | 1.26 | **1.78** |
| Response time, median / 95th percentile | 30.7 / 68.9 s | 40.6 / 87.7 s | **28.0 / 61.9 s** |
| 1,000 pages, card always busy / a quarter of the time | 604 / 2,416 INR | 398 / 1,591 INR | **280 / 1,122 INR** |

A shop with 300 bills a month pays about 84 to 340 INR. Quantisation cost no accuracy here. **Measured with version 2, 2.9 questions a bill. Version 5 asks 3.8 on public bills**: by the average time of a question about 45 s a page and 370 INR for 1,000 pages. That is an estimate until the next GPU run.

## Try it

```bash
pip install -r track4/requirements.txt
python track4/app.py                              # sample bills, no key, no GPU: http://127.0.0.1:8040
python track4/app.py --mode own --server http://localhost:8000/v1     # your bills, Patram on your own GPU
python track4/app.py --mode hosted                # your test bills, hosted Patram; key in PATRAM_API_KEY
python track4/run_track4.py --version 5 --own     # all numbers of the first table, from saved answers
python track4/run_track4.py --version 6 --own     # the 60 new Hindi bills; --version 5 --own --sets hindi3 for the older version on them
```

The page always says where pictures go. Bills and books stay in `track4/data/`.

## How it uses Patram

1. **Three short questions a bill**, asked at the same time: the values of the register with amount and rate of every row, the enlarged header, and quantity x price. Patram copies, it never calculates.
2. **Code checks**: GSTIN check digit, rows = taxable value, taxable value + tax = total, tax = rate x rows, rate legal on that date, kind of tax, date.
3. **One more look only where a check fails**, at that part of the page. A value is replaced only if two of three looks give it and every sum then fits. An error printed on the bill looks the same each time, so it stays an error.
4. **On Hindi bills**: the strip at the top shows only the seller, so that seller and buyer are not mixed up. Devanagari digits are copied as printed, and code turns them into numbers. A bill in Hindi takes about 10 questions, against 4 to 5 for our English ones.
5. **Everything else goes to a person**, with the reason and the other value seen.

Credit is put **on hold** if the GSTIN is wrong or somebody else's, the tax does not fit, the page is no tax invoice, or the bill was entered before.

**From bills to accounts:** every confirmed bill becomes an entry with debit and credit. Trial balance, profit and loss, balance sheet, papers for a bank loan and figures for GSTR-3B, GSTR-1, GSTR-9 and ITR-4 come from that one table, by code.
**Questions** in English or Hindi ("How much credit is on hold?") are turned into a query by Patram and run by DuckDB: 62 of 65 right, Patram alone 16.

## Where it fails

- **Hindi bills are harder**: in the newest test a wrong value was accepted on 4 of 60, and 16 of 40 correct ones needed a person. A bill with Devanagari digits still leaves about 5 of its 12 fields to a person. If every look drops the same small sign in a shop's name, nothing on the page shows it; the GSTIN still names the right shop.
- **On 2 of 120 public bills**: the buyer's name was taken as the seller's (`syn_0_01091`), and a bill number `202526/01839` was read as `20252601839` (`syn_0_00513`). Every look gave the same wrong answer.
- **All test bills are synthetic**; the handwriting is a font. No accountant or bank has checked the statements, and no real TallyPrime has imported the files yet.
- We have not yet tested it with shop owners. Working time saved is an estimate, see [`DETAILS.md`](DETAILS.md).
- **The statements are checked by a second program.** [Beancount](https://beancount.github.io), a bookkeeping program that has nothing to do with ours, gets the same journal and works out its own balances: 169,460 figures of the trial balance, profit and loss, and balance sheet, on the journal of 40 test trucks and 200 invented shops, none different (`python track4/crosscheck.py`). The order in which GST credit is used gives the example of [CBIC circular 98/17/2019](https://gstcouncil.gov.in/sites/default/files/2024-06/circular-98-17-2019-gst.pdf). Beancount knows no GST, so the tax returns and the bank forms are worked out a second time from the raw journal, with exact decimals and another method (`python track4/crosscheck_tax.py`): 93,558 figures of GSTR-3B, GSTR-1, GSTR-9, ITR-4, GST history, open bills by age, working capital, loan form and stock statement, none different. It also proves for each month that no legal order of the credit needs less cash. A planted error in any of the forms is noticed. This shows that the sums are right, not that every bill was booked to the right account; no accountant has looked at the reports.
- 28 seconds a page (version 2, measured; about 45 with version 5, estimated) is slow at a counter, so bills are read in the background.

Older versions, accuracy per field, prices with sources, the statements and all files: [`DETAILS.md`](DETAILS.md). Public bills: [Divya52/indian-gst-invoices](https://huggingface.co/datasets/Divya52/indian-gst-invoices), CC BY 4.0.
