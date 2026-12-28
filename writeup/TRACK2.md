# Track 2: Read once, then answer with the page

**G2B Live Archive. Questions in English and Hindi over scanned circulars, contracts and price memos.**

Code: https://github.com/syehsyoh-dokling/G2B-Patram-Competition (`track2/`). Demo: https://g2b.muwahid.org, button "Demo only", then Live Archive. Video, 3 minutes: https://youtu.be/6277zZ02pHo. Live test results: https://g2b.muwahid.org/#/results

## One application for all four tracks

G2B joins the four tracks in one working application. It is built for companies that live by goods and paper: truck and transport companies, logistics firms, distributors, warehouses and shops. Their real problem is the same: money leaves before anybody has compared the papers. In G2B one purchase keeps one ID all the way: the truck's papers are checked at the gate (Track 1), contracts, price memos and circulars answer questions (Track 2), the invoice is verified (Track 3), the bill goes into the books (Track 4), and only then can the goods and the transport be paid. This write-up covers the archive.

## Our question

What is the best way to turn Patram's reading of a page into a system that finds and answers questions across many documents?

## Who needs it

A clerk answers all day: what does a certificate cost now, who pays half, until when? The answer is in a scanned circular, and some circulars have been replaced by newer ones. In Assam, eighteen offices went on charging 2% after the registration fee had risen to 3%: Rs 58.64 lakh were lost on 303 deeds (CAG report). A wrong fee said with confidence is worse than "not found".

## How it works

1. **Read.** Patram reads each page once as Markdown, HTML and JSON. Tables and charts are cut out and read again.
2. **Link.** Patram copies "replaces No. ..." from page 1. Code follows the link to the newest circular.
3. **Find.** Word search over whole pages. A Hindi question is asked in six ways, and three must agree.
4. **Answer.** Patram answers from the text of the best pages and quotes the words. DuckDB calculates over tables.
5. **Check.** Code shows an answer only if its words and numbers are on the page, and Patram, looking at the picture of that page, does not disagree. An answer that nobody confirms is not shown.

Every answer names its document and page.

## Results

100 questions of our own over 29 documents, run once. 80 have an answer, 20 do not. **Check it yourself, without an account:** https://g2b.muwahid.org/#/results/track-2 shows the result, the 66 newest questions one by one with their pages, and Patram alone beside G2B.

| What Patram or OCR gives | Right answers (80) | Right "not found" (20) | Wrong answers shown (100) |
|---|---|---|---|
| Plain OCR text | 52% | 90% | 28% |
| Patram as Markdown | 72% | 85% | 21% |
| Patram as JSON | 72% | 90% | 18% |
| Patram looks at three page pictures instead of text | 66% | 90% | 24% |
| **Patram's text, version links, checks in code, one look at the cited page** | 72% | 95% | **6%** |

Following "replaces No. ..." put the right page first in 93% instead of 29%.

**Newer and harder.** Six more sets were each written and frozen before Patram read a page of them, and run once. On the last one, 66 questions about rules and in Hindi, the system gave 54 right answers and showed 1 wrong one. The version before gave 49 and 7.

**Public benchmark.** On five European Union reports of ViDoRe V3 (161 pages, 83 questions, 66 of them scored for the answer) Patram as Markdown reached 42% right answers and OCR 39%. The interval runs from -6 to +12 points, so **we did not show a gain there**, not on clean pages and not on worn ones.

## What we learned

- The way of reading hardly changes which page is found. It changes whether the answer is right.
- Most of the fall in wrong answers comes from checks after the answer, not from a better first answer.
- "Not found" has to be a normal result.

## In the application

The same search runs on a company's archive. Every truck paper and invoice is filed there by itself. A new price memo is compared with all invoices, old ones too. A person can also ask how things stand with one truck. The demo holds an example question in English and in Hindi for each of eleven pages of the menu.

## Limits

- **We wrote most documents and questions ourselves.** Real circulars are longer and messier.
- **66 questions are a small test:** 1 wrong answer could by chance have been 0 or 5.
- **Some right answers are held back.** 12 of the 66 had no right answer, and 11 of these were simply "not found" or left out.
- **The open demo answers the example questions only.** It works from saved answers of Patram. Your own questions need a key or your own GPU.
- **Nobody outside our team has used it yet.** It was not tested in the Playground: it is a program.

## Conclusion

| | Patram alone | Patram + orchestration |
|---|---|---|
| Right answers (80 questions) | 66%, looking at page pictures | **72%** |
| Wrong answers shown (100 questions) | 24% | **6%** |
| Right page first, when a circular replaces another | 29% | **93%** |

Reading is Patram's strength. Which circular counts, and whether an answer may be shown, is the work of the steps around it. They bring few more right answers, but only a quarter of the wrong ones. On public reports we found no gain, so we claim it for our kind of documents only.

**Next:** longer real circulars, questions from people outside our team, more Indian languages.
