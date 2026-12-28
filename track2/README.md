# Track 2: read once, then answer with the page

**Our question:** what is the best way to turn Patram's output into a system that finds and answers questions across many documents?

**The finding.** Read every page once with Patram, answer from that text, and let code check the answer. On our 100 test questions the wrong answers shown to the user fall from
28% (plain OCR) to 6%. The reading does not decide which page is *found*; it decides whether the *answer* is right. **On five public reports this gain does not appear:** there Patram and OCR do equally well.

| 100 questions, 29 documents, run once | right answer (80) | right "not found" (20) | wrong answer shown (100) | seconds |
|---|---|---|---|---|
| plain OCR text | 52% (36-69) | 90% | 28% (18-38) | 0.5 |
| Patram Markdown | 72% (60-84) | 85% | 21% (12-30) | 0.5 |
| Patram JSON | 72% (61-81) | 90% | 18% (12-26) | 0.4 |
| Patram Markdown, tables and charts cut out and read again | 78% (69-86) | 85% | 17% (11-23) | 0.4 |
| Patram looks at 3 page images instead of the text | 66% (57-74) | 90% | 24% (18-31) | 4.1 |
| **text + version links + checks in code + one look at the cited page** | 72% (60-84) | 95% | **6% (2-11)** | 1.1 |

In brackets: 95% intervals, whole documents drawn again. Every table, first run and mistake is in [`DETAILS.md`](DETAILS.md).

## Who needs it

A clerk answers citizens all day: what does a certificate cost now, who pays half, until when? The answer is in a circular, but circulars are scans, phone photos and forwarded
files; some are replaced by newer ones, and some citizens ask in Hindi about an English page. A wrong fee, said with confidence, is worse than "not found". Two public cases:

- **Assam, 2022 to 2024.** Eighteen offices went on charging 2% after the registration fee rose to 3%: Rs 58.64 lakh lost on 303 deeds. The notification had reached them 35 days late.
  ([CAG report, paragraph 6.3](https://cag.gov.in/uploads/download_audit_report/2025/Chapter-VI-069a1724c0cdaa1.48254278.pdf))
- **Delhi, 2025.** An office refused pay increments of 2007 with its policy of 2010. The High Court applied the rules of 2007; the office pays Rs 20,000 costs.
  ([judgment of 29 October 2025](https://delhihighcourt.nic.in/app/showFileJudgment/75529102025CW108962024_191539.pdf))

In both, somebody used the wrong version of a rule. This system links a circular to the one that replaces it and names the page, so a person can check. Nobody in these cases used it, and we have no users yet.

In the application G2B the same search works on a company's archive of invoices, contracts and price memos: [`suite/README.md`](../suite/README.md#the-archive).

## Run it

From the folder of this repository:

```
pip install -r track2/requirements.txt
python track2/evaluate.py                       # all tables from the saved answers, one to two minutes: no key, no model, no GPU. Sets 1, 2, 3 and 5 are scored with the program of today, which has learned from them; their first readings are in the table below
python track2/evaluate.py --short               # the first lines of each
python track2/ask.py "What is the fee for an income certificate now?"
python track2/ask.py --folder D:/my_documents "Who pays half of the fee?"     # your own PDFs, scans and photos
```

The part with the public benchmark is skipped until its files are there: `python track2/benchmark_vidore.py --download --approved` (14.55 MB).

`ask.py` needs a key for the hosted model (`PATRAM_API_KEY`, or the file `suite/data/keys/PATRAM_API_KEY`) and reads each page once. We tried a folder with 10 papers of other kinds (contracts, a rate card, invoices, a till receipt, a Hindi notice): 11 of 12 questions right; one in
Hindi got "not found". The first try gave 10.

## How it works

1. **Read.** Patram reads each page as Markdown, HTML and JSON. OpenCV cuts out tables and charts, and Patram reads each one again.
2. **Link.** From page 1 Patram copies number, date and "replaces No. ...". Code follows the link, so the newest circular is used: right page first in 93% instead of 29% (14 questions).
3. **Find.** Word search (BM25 in DuckDB) over whole pages. A Hindi question is asked in six ways, three must agree, and once more with a better translation: Patram sees the titles and table rows of the documents, and code reads the day, the hour and
   everyday words from the Hindi.
4. **Answer.** Patram answers from the text of the best pages and quotes the words. DuckDB calculates over tables.
5. **Rules on another page.** "Schools pay one quarter": Patram judges each such sentence of the document alone, for this case. Code reads the change from its words and calculates.
   "Between 10 pm and 5 am" or "less than 2 hectares" is compared with the question by code. If the judgements are divided, the user gets the rule and no amount.
6. **Check.** Code shows an answer copied from a page only if its words and numbers are on that page and Patram, looking at the picture of it, does not disagree. For an amount that is worked out, the printed amount and the rule must be on the pages.
7. **Second reading.** Patram reads the whole document again and works in written steps. If it says something else, three short questions decide. An answer that nobody confirms is not shown.

## New questions, each set run once

Every set was written and fixed with hashes before Patram read a page of it (`fresh*/FROZEN.txt`). After each run we repaired the program, so the next set was needed.
L, M, R and V are versions of this system, each built on the one before.

| set | system before | right | wrong shown | new system | right | wrong shown |
|---|---|---|---|---|---|---|
| 1. market yard, 65 questions | L | 45 | 10 | M | 47 | 8 |
| 2. town office, 75 | L | 52 | 9 | M | 61 | 8 |
| 3. rules, 40 | L | 27 | 7 | M | 31 | 5 |
| 4. rules and Hindi, 60 | M | 34 | 15 | R | 42 (first run 44) | 9 |
| 5. rules and Hindi, 70 | R | 47 | 8 | V, first try | 46 | 7 |
| **6. rules and Hindi, 66** | R | 49 | 7 | **V** | **54** | **1** |

**System V adds a second reading and compares conditions in code.** The first try brought nothing on set 5 (46 right against 47), although it had gained 9 right answers on the older sets it was built on. That run showed
the causes: rules used although the question names no such age, hour or number, and Hindi questions translated wrongly (Sunday became Saturday). Set 6 was written and fixed while we tried the repair on the older sets, and run once when the code was fixed too:
+8 points right (95% interval +2 to +14) and -9 points wrong answers (-16 to -3). In Hindi 23 of 26 are right, against 18. No code was changed after that, except for a lock that does not touch this set.

## A public benchmark

Five European Union reports of [ViDoRe V3](https://huggingface.co/datasets/vidore/vidore_v3_hr) (subset HR, CC BY 4.0), 161 pages, 83 questions. We also drew every page again as a scan, a
phone photo or a forwarded picture. Facts for scoring 66 answers were written from the reference answers and fixed before any new answer was made (`results/FROZEN_worn.txt`).

| pages | read by | nDCG@10 | right page in the first 3 | right answer | against OCR, 95% interval |
|---|---|---|---|---|---|
| clean | OCR | 0.650 | 88% | 26 of 66 (39%) | |
| clean | Patram Markdown | 0.663 | 89% | 28 of 66 (42%) | -6 to +12 points |
| clean | Patram Markdown + elements | 0.643 | 88% | 29 of 66 (44%) | -6 to +14 |
| worn | OCR | 0.648 | 86% | 28 of 66 (42%) | |
| worn | Patram Markdown | 0.668 | 90% | 29 of 66 (44%) | -6 to +9 |
| worn | Patram Markdown + elements | 0.655 | 89% | 29 of 66 (44%) | -8 to +11 |

**Patram is not shown to be better than OCR here, on clean or on worn pages.** We had expected the wear to hurt OCR; it did not. Fewer than half of the answers are right for any reader: many
questions ask for an explanation ("Describe ...", "Analyze ..."), 38 of the 66 need two facts or more, and our system answers in a few words. On our own circulars the gain comes mostly from charts
(9 of 12 right against 1 of 12) and tables. So take the 6% as a result for short office circulars with fees and dates, not for long reports.

## What else we measured

- **Hindi.** Translate the question, not the library: right page first in 84%, against 0% for Hindi as typed. BharatGen's own Param 2 Embedding finds it better still (84% against 57% on 37 newer questions), but
  needs a GPU and is not in the application.
- **Calculations** over tables: 26 of 26 numbers right with the table engine, one with a wrong unit; Patram alone 21 of 26.
- **Four real Indian documents about trucks**, half of the pages Hindi, 30 questions: 25 right, 3 wrong shown, with M and R alike (the version before them, when these questions were new: 25 right, 2 wrong shown).
- **Open weights** on our own GPU give the same content as the hosted API in 24 of 30 answers.

## Limits

- Except for the public benchmark and the four truck documents, we wrote documents and questions ourselves. Real circulars are longer and messier.
- **One run on 66 questions is a small test:** 1 wrong answer shown can by chance be 0 or 5. On the 257 older questions, which have few rules, V is level with R: 228 against 227 right, 11 wrong shown by both.
- **More answers are withheld on English questions than needed:** in set 6 V has 31 of 40 right in English, no more than R; 8 of the other 9 got "not found".
- **Questions with a rule stay harder:** 20 of 26 are right in set 6.
- Pages in other Indian languages than Hindi were not tested. Questions in Gujarati, Tamil, Bengali, Telugu and Kannada were, in the application, with a small set of our own ([main README](../README.md#known-limits)).
- Everything sent to the hosted model was synthetic, openly licensed or an official publication; sources and licences are in [`DETAILS.md`](DETAILS.md#sources-and-licences).
