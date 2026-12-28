# G2B, Verify Prior to Pay: from the truck's papers to the books

**Track 1 entry, joined to Tracks 2, 3 and 4 in one application. Patram 1.5 reads, fixed rules check, and a person decides only what is in doubt.**

Demo: https://g2b.muwahid.org, button "Demo only". Every test result, case by case: https://g2b.muwahid.org/#/results. Video, 3 minutes: https://youtu.be/6277zZ02pHo. Code: https://github.com/syehsyoh-dokling/G2B-Patram-Competition (`track1/dispatch/workflow7.json`)

## The problem of a real business

Goods move on paper. A truck arrives with a tax invoice, an e-way bill and a lorry receipt. Somebody compares them by eye, somebody else looks for the agreed price, a third person types the bill into the books, and the money leaves. Each step trusts the one before. One wrong character is enough:

- A wrong vehicle number without a satisfactory explanation: a penalty of Rs 5,01,322 was upheld (GST Appellate Tribunal, Lucknow).
- Invoices with the GSTIN of the wrong branch: the tax office refused a credit of 5.65 crore rupees (case before the Delhi High Court).

**Who it is for:** truck and transport companies, logistics firms, distributors, wholesalers and warehouses, factories that buy goods, and small shops with a GST number.

## One purchase, one ID, four tracks

1. **May this truck leave? (Track 1)** The papers of the truck must agree. The answer is GO, HOLD with the reason, or PERSON. This is the way in: without GO, nothing goes further by itself.
2. **What was agreed? (Track 2)** Contracts, price memos and circulars answer questions in English and Hindi, and every answer shows its page. A new price memo is compared with all invoices.
3. **Is the invoice right? (Track 3)** Every value is accepted, sent to review, or abstained from.
4. **Into the books (Track 4)** The bill enters the purchase register. One journal gives 15 reports: accounts, figures for a bank loan and drafts of the GST forms.

Only then can the goods and the transport be paid, so far in a test bank. In three runs of 40 purchases all 120 ended as planned, and none of the 54 problem purchases was paid.

## Track 1, the workflow in the BharatGen Playground

One PDF of a truck goes in; every step is a block. **Patram copies**, it never decides: twelve looks read the three papers, each paper with questions worded differently, and a thirteenth look asks what lies on the pages behind them. **A value counts only if two looks agree.** **Sixteen rules** then compare vehicle, invoice number, bill number, GSTINs, value, dates, packages and validity against distance. A paper of another truck behind the three calls a person.

## Results: Patram alone, and with our orchestration

The expected answers were written down before anything was read.

| Track and test | Patram alone | Patram + orchestration |
|---|---|---|
| **1. Playground, 60 new trucks: right** | 30 | **51** |
| **1. The same: problem trucks let go (36)** | 22 | **0** |
| **1. Playground, pack of 15 trucks: right; let go (10)** | 7; 8 | **14; 0** |
| 1. The same 60 through the API and our web application: right; let go (36) | 30; 12 | **59; 0** |
| 2. 100 questions to documents: wrong answers shown | 24 | **6** |
| 2. 66 newer, harder questions, 26 in Hindi: right; wrong shown | not run | **54; 1** |
| 3. 212 wrong or damaged invoices: approved | 18 | **2** |
| 3. 188 correct invoices: approved without a person | 14 | **176** |
| 4. 288 new bills: a wrong value got through | 87 | **7** |
| 4. 73 faulty bills: stopped | 0 | **73** |

The clean trucks that a person had to look at: 6 of 24. These 75 trucks ran with `workflow6.json`: the same twelve looks and rules. `workflow7.json`, the one we submit, adds the thirteenth look. On 16 more trucks with a fourth page it stopped all 6 with a foreign paper and 3 of 10 good ones; the daily limit of the Playground kept us from running the 75 again.

**Speed and cost.** Track 1 costs 65 credits for a truck in the Playground. For bills on one Tesla T4 in 4-bit: 1.78 pages a minute, median 28 seconds a page, 280 INR for 1,000 pages, and 98.1% of values right against 97.9% in FP16. That was measured on 36 bills with version 2 of the reader; for newer versions we estimate 45 seconds and 370 INR.

## Real Indian documents and phone photos

Most test papers are synthetic, because the rules forbid real PAN and bank data. These were not:

| Test | Result |
|---|---|
| 4 official circulars about trucks, 22 pages, Hindi and English, 30 questions | 25 right, 2 wrong answers shown (first run) |
| 3 filled e-way bills in the government's own manual, 26 values | 16 accepted and right, 3 accepted and wrong, 7 to a person (first run) |
| 5 rulings of the Allahabad High Court, 30 values | Patram alone 28 right; G2B 30, after a repair made on the same five |
| 18 casual phone photos of our own papers on a laptop screen, 5 trucks | 124 of 125 values right at the first look; 5 of 5 decisions right |

## What we learned

Patram reads well: 99.2% of the values on 126 trucks were right at the first look. It decides badly: asked in one word whether a truck may leave, it let all 78 problem trucks go. Reading twice is not enough either, because it repeats its mistakes. The gain comes from checks in code, a second narrow look, and the freedom to say "a person must look".

## Honest limits

- **Most test papers are synthetic,** also the 120 bills from the public dataset. Not tested: a full set of real truck papers with stamps and handwriting, printed papers photographed with a phone, and real crumpled bills.
- **Nobody uses it yet:** no transport company, no shop owner. No accountant has checked the reports.
- **It can miss.** On 48 trucks drawn to be hard the application let 1 of 24 problem trucks go: one digit too many in a long number. 0 of 36 means that the true share is below about 8%, not zero.
- **No gain on the public benchmark of Track 2:** 42% right on ViDoRe V3 against 39% with OCR, which is not proven. CORD-v2 has not run.
- The Android app is built but was not tried on a real phone.

## Conclusion

The same model on the same papers is unsafe alone and useful inside a process. Alone it let 22 of 36 problem trucks go in the Playground; with our workflow 0. The four tracks are one chain: a mistake that passes the gate still meets the archive, the invoice check, the books and the payment rules before money leaves.

**Next:** real papers from a transport company, a real accountant, and a test on real phones.
