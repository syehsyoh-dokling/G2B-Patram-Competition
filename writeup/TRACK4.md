# Track 4: From a photo of a bill to the books of a shop

**G2B purchase books, Built for Bharat. Bills in English and Hindi, on one small GPU.**

Code: https://github.com/syehsyoh-dokling/G2B-Patram-Competition (`track4/`). Demo: https://g2b.muwahid.org, button "Demo only", then Purchase Register. Video, 3 minutes: https://youtu.be/6277zZ02pHo. Live test results: https://g2b.muwahid.org/#/results

## One application for all four tracks

G2B joins the four tracks in one working application. It is built for companies that live by goods and paper: truck and transport companies, logistics firms, distributors, warehouses and shops. Their real problem is the same: money leaves before anybody has compared the papers. In G2B one purchase keeps one ID all the way: the truck's papers are checked at the gate (Track 1), contracts, price memos and circulars answer questions (Track 2), the invoice is verified (Track 3), the bill goes into the books (Track 4), and only then can the goods and the transport be paid. This write-up covers the books.

## The problem

A small shop with a GST number gets its purchase bills on paper. To claim the tax credit, each bill must match what the supplier reported, so one wrong character in a GSTIN or bill number can cost the credit. India has 14.87 million normal GST taxpayers, and 76.9% of all active ones are proprietorships (GSTN, June 2026).

## What it does

The owner photographs a bill with our Android app, or sends it by email, upload or a folder. Patram 1.5 copies the values and code checks them. The owner looks only at the fields in doubt, next to the picture. Then the bill stands in the purchase register with its tax credit, and its picture in the archive.

Every bill, payment, sale and expense becomes one entry with debit and credit. From these entries the program works out 15 reports: the accounts of the business, the figures a bank asks for with a loan, and drafts of the GST and income tax returns. They go out as CSV, Excel or on paper. Nothing is filed.

## How Patram is used

1. **It reads the page** and returns a short JSON. It is told to copy, never to calculate.
2. **It looks again** at the enlarged header, for the values that no sum can prove. On a page with Hindi it copies the digits as they are printed.
3. **Code checks** the GSTIN check digit, quantity times price, all sums, legal tax rates and dates.
4. **Where a check fails,** Patram gets one more question about that part only. If the doubt stays, a person decides.

## Results

288 new bills, each read once after the code was frozen. **Check it yourself, without an account:** https://g2b.muwahid.org/#/results/track-4 shows the result, the 60 newest Hindi bills one by one with their pictures, and Patram alone beside G2B.

| Bills | Patram alone: a wrong value got through | G2B: a wrong value got through | Faulty bills stopped |
|---|---|---|---|
| 120 public | 29 | **2** | none among them |
| 60 of our own, damaged | 13 | **0** | 29 of 29 |
| 48 of our own, several GST rates | 5 | **0** | 24 of 24 |
| 60 in Hindi or both languages | 40 | **5** | 20 of 20 |
| **Together: 288** | 87 | **7** | **73 of 73** |

185 of 215 correct bills needed nobody. 8 of 3,456 fields were accepted and wrong.

**Hindi, repaired and tested again.** Patram makes most of its mistakes when it turns Devanagari digits into 0 to 9. We now ask for the digits as printed, and code converts them. On 60 newer Hindi bills a wrong value got through on 4; the older version let 10 through. No wrong amount was accepted.

## Speed, cost and a smaller model

Open weights on Tesla T4 (16 GB), the same 36 public bills, one page at a time.

| | FP16, two cards | 8-bit, one card | **4-bit, one card** |
|---|---|---|---|
| Right values | 97.9% | 97.7% | **98.1%** |
| Pages a minute | 1.66 | 1.26 | **1.78** |
| Median time for a page | 30.7 s | 40.6 s | **28.0 s** |
| 1,000 pages, card always busy | 604 INR | 398 INR | **280 INR** |

We chose 4-bit: one card, less than half the cost, and no loss that we could measure. These figures are from version 2 of the reader. The newer versions ask more questions; we estimate about 45 seconds and 370 INR for 1,000 public bills, and clearly more for Hindi bills.

## Limits

- **No real handwritten or crumpled bills were tested,** and no shop owner has used it yet.
- **Hindi bills need a person more often:** 24 of 40 correct ones went through alone, against 161 of 175 of the others.
- **No accountant or bank has checked the reports.** A second bookkeeping program, Beancount, gives the same figures.
- **GSTR-2B, the supplier's side of the match, is not read yet.** The files for Tally have not been imported into a real TallyPrime.

## Conclusion

Patram alone let a wrong value through on 87 of 288 bills and stops no faulty bill, because it does not check. With the checks it was 7 of 288, and all 73 faulty bills were stopped. One 16 GB card is enough: 4-bit reads as well as FP16 here, at 280 INR for 1,000 pages. An ordinary server without a GPU is not enough: ours (4 cores, 8 GB) runs the application, and Patram stands elsewhere.

**Next:** real crumpled and handwritten bills on real phones, GSTR-2B, a real TallyPrime, and an accountant who reads the reports.
