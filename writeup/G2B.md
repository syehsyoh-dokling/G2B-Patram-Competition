# G2B: Verify Prior to Pay. From the Truck's Papers to Your Books

**Submitted to Track 1, the entry to one application for all four tracks. Patram 1.5 reads, fixed rules check, and a person decides only what is in doubt.**

**Start here.** These two pages join our separate documents into one. Each of them goes deeper:

- **Try it:** https://g2b.muwahid.org, button "Demo only", no account needed, in English or Hindi. The example cloud of the gate camera: https://camera-g2b.muwahid.org
- **Watch it:** the video, 3 minutes: https://youtu.be/6277zZ02pHo
- **Read the guide:** [WALKTHROUGH](https://github.com/syehsyoh-dokling/G2B-Patram-Competition/blob/main/WALKTHROUGH.md) shows click by click how to use G2B, with five things to try in five minutes.
- **Read the flow:** [README](https://github.com/syehsyoh-dokling/G2B-Patram-Competition/blob/main/README.md) follows one purchase step by step, with the result of each step; [DETAILS](https://github.com/syehsyoh-dokling/G2B-Patram-Competition/blob/main/DETAILS.md) has every test and limit.
- **Check the results:** https://g2b.muwahid.org/#/results, with single cases to open.
- **Run Track 1 in the Playground:** import [workflow7.json](https://github.com/syehsyoh-dokling/G2B-Patram-Competition/blob/main/track1/dispatch/workflow7.json) and follow [its guide](https://github.com/syehsyoh-dokling/G2B-Patram-Competition/blob/main/track1/dispatch/WALKTHROUGH.md). All code: https://github.com/syehsyoh-dokling/G2B-Patram-Competition
- **One track in depth:** [Track 1](https://github.com/syehsyoh-dokling/G2B-Patram-Competition/blob/main/writeup/TRACK1.pdf), [Track 2](https://github.com/syehsyoh-dokling/G2B-Patram-Competition/blob/main/writeup/TRACK2.pdf), [Track 3](https://github.com/syehsyoh-dokling/G2B-Patram-Competition/blob/main/writeup/TRACK3.pdf), [Track 4](https://github.com/syehsyoh-dokling/G2B-Patram-Competition/blob/main/writeup/TRACK4.pdf), two pages each.

## The problem of a real business

Goods move on paper. A truck arrives with a tax invoice, an e-way bill and a lorry receipt. Somebody compares them by eye, somebody else looks for the agreed price, a third person types the bill into the books, and the money leaves. Each step trusts the one before. One wrong number is enough:

- A wrong vehicle number without a satisfactory explanation: a penalty of Rs 5,01,322 was upheld (GST Appellate Tribunal, Lucknow).
- Invoices with the GSTIN of the wrong branch: the tax office refused a credit of 5.65 crore rupees, and the company had to go to the Delhi High Court to get it back.

**Who it is for:** truck and transport companies, logistics firms, distributors, wholesalers, warehouses, factories, and any other company with a GST number that buys goods.

## Track 1 is the entry; one ID joins all four tracks

When the papers of a truck enter our application, the purchase gets one ID, for example `TX-000001`. Every later step writes to the same ID, so each payment can be traced back to its papers.

| Same ID | Question | What happens |
|---|---|---|
| **Track 1: the entry** | May this truck leave? | The three papers must agree. The answer is GO, HOLD with the reason, or PERSON |
| **Track 2: the archive** | What was agreed? | Contracts, price memos and circulars answer in English and Hindi and show the page. The papers of the truck are kept here too |
| **Track 3: the invoice** | Is the invoice right? | Every value is accepted, sent to review, or abstained from |
| **Track 4: the books** | What do we owe and own? | One journal gives 15 reports: accounts, figures for a bank loan, drafts of the GST forms |
| **Payment** | May the money leave? | Only if the gate says GO, the truck has come, and the purchase stands in the books and keeps to its order. So far in a test bank |

In three runs of 40 new purchases, from the truck to the payment, all 120 ended as planned, and none of the 54 problem purchases was paid. A simulated person answered where the program asked for one.

## Track 1, the workflow in the BharatGen Playground

One PDF of a truck goes in; every step is a block. **Patram copies**, it never decides: twelve looks read the three papers, each paper with questions worded differently, and a thirteenth look asks what lies on the pages behind them. **A value counts only if two looks agree.** **Sixteen rules** then compare vehicle, invoice number, bill number, GSTINs, value, dates, packages and validity against distance. A paper of another truck behind the three calls a person.

## Results: Patram alone, and with our orchestration

Tested on synthetic papers, on real public documents, and on phone photos. The trucks ran in the [BharatGen Playground](https://playground.bharatgen.com/) and in our web application [g2b.muwahid.org](https://g2b.muwahid.org). Expected answers were fixed before the synthetic tests.

| Track and test, synthetic papers | Patram alone | Patram + orchestration |
|---|---|---|
| **1. Playground, 60 new trucks** | 30 right; 22 of 36 let go | **51 right; 0 of 36 let go** |
| 1. Our web application, the same 60 (seen before) | 30 right; 12 of 36 let go | **59 right; 0 of 36 let go** |
| **1. Our web application, 72 trucks new to it** | 34 right; 17 of 48 let go | **68 right; 0 of 48 let go** |
| 1. Playground, pack of 15 trucks (seen before) | 7 right; 8 of 10 let go | **14 right; 0 of 10 let go** |
| 1. Our web application, the same 15 | 9 right; 0 of 10 let go | **15 right; 0 of 10 let go** |
| 2. 100 questions to documents: wrong answers shown | 24 | **6** |
| 2. Of these, 80 with an answer: answered right | 66% | **72%** |
| 2. 66 newer, harder questions, 26 in Hindi: right; wrong shown | not run | **54; 1** |
| 3. 212 wrong or damaged invoices: approved | 18 | **2** |
| 3. 188 correct invoices: approved without a person | 14 | **176** |
| 4. 288 new bills: a wrong value got through | 87 | **7** |
| 4. 73 faulty bills among them: stopped | does not check | **73** |

"Let go" counts trucks with a problem; "seen before" means that an earlier version had read them. G2B never lets Patram decide, so "Patram alone" beside the web application got the three pages and all rules through the API. Patram alone can be made careful: with its own values and all rules it let only 1 of the 36 go, but it stopped 17 of 24 clean trucks. Our workflow in the Playground stopped 6 of 24. The 75 trucks ran there with `workflow6.json`: the same twelve looks and rules. `workflow7.json`, the one we submit, adds the thirteenth look. On 16 more trucks with a fourth page it stopped all 6 with a foreign paper and 3 of 10 good ones; of the pack it ran trucks 1 to 7, 6 right and none let go, until the Playground's daily limit stopped the run.

**Speed and cost.** By hand, one person of our team needed 10 to 12 minutes for the three papers of a truck; Patram's looks at them take 15 to 39 seconds. Track 1 costs 65 credits for a truck in the Playground. For bills on one Tesla T4 in 4-bit: 1.78 pages a minute, median 28 seconds a page, 280 INR for 1,000 pages, and 98.1% of values right against 97.9% in FP16. That was measured on 36 bills with version 2 of the reader; for newer versions we estimate 45 seconds and 370 INR.

## Real Indian documents and phone photos

Most test papers are synthetic, because the rules forbid real PAN and bank data. These tests ran through the API and our application, not in the Playground:

| Test | Patram alone | Patram + orchestration |
|---|---|---|
| **Real:** 4 official circulars about trucks, 22 pages, Hindi and English, 30 questions | not run | 25 right, 2 wrong answers shown (first run; later versions 3) |
| **Real form:** 3 filled e-way bills in the government's manual, 26 values | 18 right, 8 wrong | 16 accepted and right, 3 accepted and wrong, 7 to a person (first run) |
| **Real:** 5 rulings of the Allahabad High Court, 30 values | 28 right | 30 right, after a repair made on the same five |
| **Phone:** 18 casual photos of our synthetic papers on a laptop screen, 5 trucks | 124 of 125 values right at the first look | 5 of 5 decisions right |

## What we learned

Patram reads well: 99.2% of the values on 126 trucks were right at the first look. It decides badly: in that same earlier test, asked in one word whether a truck may leave, it let all 78 problem trucks go. Reading twice is not enough either, because it repeats its mistakes. The gain comes from checks in code, a second narrow look, and the freedom to say "a person must look".

## Honest limits

- **Most test papers are synthetic,** also the 120 bills from the public dataset. Not tested: a full set of real truck papers with stamps and handwriting, printed papers photographed with a phone, and real crumpled bills.
- **Nobody uses it yet:** no transport company, no shop owner. No accountant has checked the reports.
- **It can miss.** On 96 trucks drawn to be hard the application lets 1 of 44 problem trucks go, for one digit too many in a long number; at first reading it was 2 of 44, one through a mistake of ours that is corrected. 0 of 36 means that the true share is below about 8% (95% confidence), not zero.
- **No gain on the public benchmark of Track 2:** 42% right on ViDoRe V3 against 39% with OCR, which is not proven. CORD-v2 has not run.
- The Android app is built but was not tried on a real phone.

## Conclusion

The same model on the same papers is unsafe alone and useful inside a process. Alone it let 22 of 36 problem trucks go in the Playground; with our workflow 0. One ID joins the four tracks into one chain: a mistake that passes the gate still meets the archive, the invoice check, the books and the payment rules before money leaves.

**Next:** real papers from a transport company, a real accountant, and a test on real phones.
