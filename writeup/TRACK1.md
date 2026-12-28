# Track 1: May this truck leave?

**G2B, Verify Prior to Pay. Three papers of a goods truck in, one answer out: GO, HOLD or PERSON.**

Code: https://github.com/syehsyoh-dokling/G2B-Patram-Competition (`track1/dispatch/workflow7.json`). Demo: https://g2b.muwahid.org, button "Demo only". Video, 3 minutes: https://youtu.be/6277zZ02pHo. Live test results: https://g2b.muwahid.org/#/results

## One application for all four tracks

G2B joins the four tracks in one working application. It is built for companies that live by goods and paper: truck and transport companies, logistics firms, distributors, warehouses and shops. Their real problem is the same: money leaves before anybody has compared the papers. In G2B one purchase keeps one ID all the way: the truck's papers are checked at the gate (Track 1), contracts, price memos and circulars answer questions (Track 2), the invoice is verified (Track 3), the bill goes into the books (Track 4), and only then can the goods and the transport be paid. This write-up covers the first step.

## The problem

A goods truck in India carries the seller's tax invoice, the e-way bill and the lorry receipt. A dispatch clerk compares them by eye. One wrong character is easy to miss and expensive:

- The e-way bill said 3552, the truck was 5332. It was stopped in May 2018; the penalty was cancelled more than five years later (Allahabad High Court).
- A wrong vehicle number without a satisfactory explanation: a penalty of Rs 5,01,322 was upheld (GST Appellate Tribunal, Lucknow).
- 156.21 million e-way bills were made in October 2026 alone (IBEF).

The check is for companies that buy or send goods. It is not one of the 18 templates of the Playground.

## The workflow

One PDF of a truck goes in. Every step is a block of the Playground.

1. **Patram copies.** Nine Extract blocks read each paper three times, with the questions worded differently. Patram also says if a value is struck out or covered. Three more blocks read only the long codes. A thirteenth look asks what lies on the pages behind the three papers.
2. **A value counts only if two looks agree.** For GSTINs, bill numbers and vehicle numbers, another paper of the same truck can settle a doubt.
3. **Sixteen rules compare the papers:** vehicle, invoice number, bill number, GSTINs and their check digits, value, dates, packages, and validity against distance.
4. **The answer.** GO: the papers agree. HOLD: two papers contradict each other, and the rule is named. PERSON: a value is covered, altered, missing or not certain, or a paper of another truck lies behind the three.

Patram never decides and never calculates.

## Why not let Patram decide?

We tested that first. Patram reads well: 99.2% of the values on 126 trucks were right at the first look. But asked in one word whether the truck may leave, it let all 78 problem trucks go. With its own values and all rules written out step by step it still let 7 go.

## Results

The expected answer of every truck was written down before anything was read. **Check it yourself, without an account:** https://g2b.muwahid.org/#/results/track-1 shows the trucks one by one with their papers, and Patram alone beside G2B.

| | Right | Problem trucks let go | Clean trucks stopped |
|---|---|---|---|
| **In the Playground, 60 new trucks, other layouts: `workflow6.json`** | **51 of 60** | **0 of 36** | **6 of 24** |
| The same 60 in the Playground: Patram alone, all rules given | 30 of 60 | 22 of 36 | 4 of 24 |
| **In the Playground, the pack of 15 trucks: `workflow6.json`** | **14 of 15** | **0 of 10** | **1 of 5** |
| The same 15 in the Playground: Patram alone | 7 of 15 | 8 of 10 | 0 of 5 |
| In the Playground, 16 trucks with a fourth page: `workflow7.json` | 12 of 16 | 0 of 6 | 3 of 10 |
| Through the API, the same 60: `workflow6.json` | 53 of 60 | 0 of 36 | 5 of 24 |
| Through the API, the same 60: Patram alone, best of three ways | 36 of 60 | 1 of 36 | 17 of 24 |
| In our web application G2B, the same 60, seen before | 59 of 60 | 0 of 36 | 0 of 24 |
| In our web application G2B, 72 trucks new to it | 68 of 72 | 0 of 48 | 2 of 24 |

In the Playground no miss let a truck go: eight went to a person, one good truck was held because a digit was misread. G2B asks again about a doubtful value, so it stops fewer good trucks. `workflow7.json`, the one we submit, is `workflow6.json` with the thirteenth look; the daily limit of the Playground kept us from running the 75 trucks again. A truck costs 65 credits. The repository holds 15 trucks as PDF files with their expected answers, for a new account.

**Three trucks that nobody should guess.** A vehicle number is struck out and another one is written beside it; a dark bar covers the last valid day; a weighbridge slip lies in the place of the lorry receipt. Patram alone said GO to the first and the third. The workflow sent all three to a person and named the reason.

## After the gate

The same rules run in the application G2B. It takes the papers by email, phone or upload, tells the gate and the driver, reads the number plate from the gate picture, and keeps one ID until the supplier is paid. In three runs of 40 new purchases, all 120 ended as they should and none of the 54 problem purchases was paid. Payments go to a test bank.

## Limits

- **Most papers are drawn by us.** On three filled e-way bills from the government's manual, 16 of 26 values were accepted and right, 3 accepted and wrong, 7 went to a person. 18 casual phone photos of our papers on a screen gave 5 of 5 right decisions. No full set of real truck papers with stamps and handwriting was tested.
- **The same digit several times in a row is Patram's weak spot.** On 48 new trucks drawn to be hard, the application let 1 of 24 problem trucks go: the lorry receipt had one digit too many.
- **The look behind page 3 is careful.** It took a harmless weighment slip for a lorry receipt on 2 of 10 good trucks.
- **No clerk has used it yet.** We do not know how often papers are wrong or how much time it saves.

## Conclusion

Patram alone reads the papers well and decides badly: in the Playground it let 22 of 36 problem trucks go. With three looks and rules around it, the same model on the same papers let none go, and 51 of 60 decisions were right. The price is 6 of 24 good trucks that a person looks at. With 0 of 36 the true share is below about 8%, not zero.

**Next:** run all trucks again with the newest workflow, then real papers from a real gate.
