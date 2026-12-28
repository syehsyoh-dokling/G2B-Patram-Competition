# Track 2: all details and all runs

The short version with the finding is in [`README.md`](README.md). This file keeps every table, every first run and every mistake, in the order in which they were made.

**Read each page once with Patram, answer from that text, and let code check the answer: on 100 questions, wrong answers shown fall from 28% (plain OCR) to 6%.**
On 66 newer questions, many with rules or in Hindi, the present system V has 54 right and 1 wrong shown, the system R before it 49 and 7 ([below](#system-v-a-second-reading)).

## The problem and the user

A clerk in a district office answers citizens all day: what does a residence certificate cost now, how much relief is paid for a lost
buffalo, until when can I book the hall? The answer is in a circular, but the circulars are scans, phone photos and files forwarded
through a messaging app. Many have tables and charts, some are replaced by newer ones, and some citizens ask in Hindi about
an English page. A wrong fee, said with confidence, is worse than "I did not find it".

This track builds that search desk with Patram 1.5: it reads the pages, finds the right one, answers in a few words, names the
document and page, and says "not found" when the answer is not there.

Two public cases of a wrong version of a rule:

- **Assam, 2022 to 2024.** The registration fee for some land sales rose from 2% to 3% on 22 September 2022. Eighteen offices went on charging 2% on 303 deeds: Rs 58.64 lakh lost. The
  notification reached them 35 days late, and nine offices used the old rate in 61 cases even after that. One office later asked buyers for the rest and got Rs 2.56 lakh from eight of them.
  ([CAG report, paragraph 6.3](https://cag.gov.in/uploads/download_audit_report/2025/Chapter-VI-069a1724c0cdaa1.48254278.pdf))
- **Delhi, 2025.** A railway employee asked for two pay increments earned in 2007. The office refused with its policy of 2010. The High Court: the rules of 2007 count; the office pays
  Rs 20,000 costs. ([judgment of 29 October 2025](https://delhihighcourt.nic.in/app/showFileJudgment/75529102025CW108962024_191539.pdf))

The question we test: **what is the best way to turn Patram's output into a system that finds and answers questions across many
documents?**

**In the application G2B** this search works on the company's archive: every paper that Track 1 checked is filed there, beside contracts, memos and old files, and every invoice is compared with the prices that were agreed. How, and how well: [`suite/README.md`](../suite/README.md#the-archive).

## The finding

On 100 test questions over 29 synthetic documents (71 pages):

1. **The reading format does not decide which page is found. It decides whether the answer is right.** With every format, and even with
   plain OCR, 93 to 99% of the needed pages are among the first three. But right answers go from 52% with OCR text to 72% with Patram Markdown and
   78% with Patram Markdown plus tables and charts that are cut out and read again. All questions right, OCR to Markdown: +15 points
   (95% interval +5 to +25).
2. **Read once and answer from the text. Do not answer from the page images.** With the same pages found, answering from the text beats
   showing Patram the three page images: +8 points all right (+2 to +13), and about ten times faster (0.4 s against 4.1 s).
3. **Then let Patram look at the cited page once, as a second opinion.** This cuts wrong answers from 11% to 6% (-5 points, -10 to -1).
   The price: it also holds back some right answers (79% to 72%). Against the OCR system, wrong answers fall from 28% to 6%
   (-22 points, -32 to -12).
4. **Search cannot tell an old circular from the new one; the documents can.** Patram reads "replaces No. ..." on page 1 and code follows the
   link. For questions on amended circulars the right page came first in 29% of cases without the links and 93% with them.
5. **For Hindi questions, translate the question, not the library.** Hindi as typed: right page first in 0 of 19. With Hindi search words written by
   Patram on each page: 26%. With the question translated by Patram: 84%. Translation is also the weakest link: on 40 more Hindi questions the
   answer is right in 21 of 40, with the same questions in English in 36 of 40, see "What goes wrong".

Not shown by our numbers: that Markdown, JSON and Markdown + elements differ from each other. Their intervals overlap (Markdown to
JSON +1, -7 to +9; Markdown to Markdown + elements +4, -3 to +13).

## How to run

From the folder `patram-orchestrator`, tested with Python 3.13 on Windows:

```
pip install -r track2/requirements.txt
python track2/run_track2.py --from-cache                # all tables from the saved raw answers in about 2 minutes: no key, no model, no GPU
python track2/run_track2.py --from-cache --split dev    # the development questions
python track2/run_track2.py --reader mock               # tests the pipeline without a model; the numbers mean nothing
python -m pytest track2/tests -q
```

Ask a question yourself. New questions need a key for the hosted model, in `PATRAM_API_KEY` or in the file
`suite/data/keys/PATRAM_API_KEY`, and the packages `openai`, `rapidocr`, `onnxruntime` and `opencv-python-headless`:

```
python track2/ask.py "What is the fee for an income certificate now?"
python track2/ask.py --folder D:/circulars "Who pays half of the fee?"     # your own PDFs, scans and photos
```

Without `--from-cache`, `run_track2.py` asks the model only for what is not in `data/cache.jsonl` yet (at most 2 requests at a time, 30 a
minute). To repeat everything with fresh model answers, give an empty file: `--cache new.jsonl` (about 1,400 requests, an hour or more).

| file | what it holds |
|---|---|
| `corpus/content.py`, `corpus/make_corpus.py` | the documents and questions, and the script that draws the pages |
| `data/` | pages, questions with expected answers, every raw model answer (`cache.jsonl`) |
| `t2/reading.py` | the five ways to read a page, and cutting it into pieces |
| `t2/library.py` | document cards, version links, index, search, translation |
| `t2/answer.py` | answering, sums, and the checks that decide about "not found" |
| `t2/second.py`, `t2/hindi_words.py`, `fresh5/`, `fresh6/` | system V and its two tests |
| `t2/rules.py`, `fresh4/` | system R and its test |
| `t2/careful.py`, `run_careful.py`, `fresh/`, `fresh2/`, `fresh3/` | system M, its test, and the three new sets with their documents, questions and saved answers |
| `run_track2.py` | everything in one run, with all tables |
| `results/test`, `results/dev` | tables, and every answer with its page and its reason |

## How it works

1. **Read.** Each page is read by Patram with the prompts BharatGen publishes for Markdown, HTML and JSON. For "Markdown + elements", OpenCV finds
   ruled tables and charts, cuts them out, enlarges them, and Patram reads each with its table or chart prompt. The baseline is a classical
   OCR engine (RapidOCR), rows kept in reading order.
2. **Describe.** From page 1 Patram gives number, date, title and which circular is replaced or corrected.
3. **Index.** BM25 in DuckDB. One entry is a whole page plus the title of its document. No embedding model is used (one was tried, see below).
4. **Find.** Three best pages. An old circular is swapped for the one that replaced it.
5. **Answer.** Patram gets the text and returns the answer, page and quoted words as JSON. Sums ("half of", "15 per cent more") are written as a formula
   and worked out by code.
6. **Check.** Code gives the answer only if the quoted words are on the cited page and every number in the answer is printed there. In system K
   Patram must also give the same answer when it looks at the image of the cited page.

## The test

- **Documents.** 29 circulars, notices and reports of an invented office, 71 pages. Every page is marked as a synthetic sample. They come as clean print, scan, phone photo and
  messaging-app copy. Five circulars have an amended version (four of them in the test part).
- **Questions.** 100 for the test (22 documents), 25 for development (7 other documents). Of the 100, 20 have no answer in the library and 22 are
  in Hindi. Expected answers and pages were written before any run.
- **Scoring by code.** Every expected number, date or word must be in the answer. Listing the whole table counts as wrong.
- **Intervals.** 95%, by drawing whole document families again 2,000 times, because questions on one document are not independent.
- **How the settings were chosen.** Only on the 25 development questions and 18 extra ones on the same 7 documents (`data/probes.json`).
  Code, questions and scoring were then fixed (`results/FROZEN.txt`, hashes; copy in `results/frozen_code`), and the test questions were
  run once. The faults listed below were not repaired after that, and the scoring was not changed. One thing was seen earlier: the reading of all 71 pages, test pages included, with the table of what each reading keeps, was done before the code was fixed. No test question was asked and no expected answer was compared.
- **One repair after the test run: the order of pages with equal scores.** An old and a new version of a page often get the same search score, and
  the database then returned them in a different order from run to run, so the saved answers could not be reproduced. Now the name of the page
  decides, and all numbers here are from that run (6 new model calls). It changed systems A and D by 1 to 2 points and no other system. The first run is kept
  in `results/test_first_run`. Because the name puts the older circular first, we also ran the opposite order (`--ties-reversed`,
  `results/test_ties_reversed`): systems H to K give the same numbers, A to G move by at most 4 points, the gain from OCR to Markdown becomes +11 (0 to +21), and the other
  findings stay.

## Results on the test questions

Per cent, 95% interval in brackets. "Wrong given" is the share of all 100 questions where a wrong or made-up answer was shown to the user.

| system | right answer (80) | right "not found" (20) | wrong given (100) | all right (100) | seconds a question |
|---|---|---|---|---|---|
| A. OCR text | 52 (36-69) | 90 (75-100) | 28 (18-38) | 60 (47-75) | 0.5 |
| B. Patram Markdown | 72 (60-84) | 85 (68-100) | 21 (12-30) | 75 (65-85) | 0.5 |
| C. Patram HTML | 59 (42-74) | 90 (75-100) | 20 (13-28) | 65 (52-79) | 0.4 |
| D. Patram JSON | 72 (61-81) | 90 (75-100) | 18 (12-26) | 76 (68-84) | 0.4 |
| E. Patram Markdown + elements | 78 (69-86) | 85 (68-100) | 17 (11-23) | 79 (71-87) | 0.4 |
| F. Patram looks at 3 page images at once | 66 (57-74) | 90 (75-100) | 24 (18-31) | 71 (64-78) | 4.1 |
| G. Patram looks at one page image after another | 65 (55-73) | 95 (83-100) | 24 (17-31) | 71 (63-79) | 2.2 |
| H. E + version links | 78 (65-89) | 85 (68-100) | 14 (7-21) | 79 (69-88) | 0.4 |
| I. H + small steps, sums by code | 80 (68-90) | 85 (68-100) | 13 (7-19) | 81 (71-90) | 0.5 |
| J. I + checks in code | 79 (67-89) | 85 (68-100) | 11 (5-17) | 80 (70-89) | 0.5 |
| K. J + Patram looks at the cited page | 72 (60-84) | 95 (83-100) | **6 (2-11)** | 77 (67-87) | 1.1 |

When H to K give an answer, the cited page is right in 99 to 100% of cases (A: 91%, E: 91%). Seconds are the median waiting time for the hosted model and do not
include reading the pages beforehand.

Right answers by type (Hindi questions are also counted in their type):

| system | text | table | chart | two pages | amended circular | not in library | Hindi |
|---|---|---|---|---|---|---|---|
| A. OCR text | 16/19 | 15/25 | 1/12 | 2/10 | 8/14 | 18/20 | 11/22 |
| B. Markdown | 17/19 | 21/25 | 7/12 | 4/10 | 9/14 | 17/20 | 13/22 |
| C. HTML | 17/19 | 20/25 | 0/12 | 3/10 | 7/14 | 18/20 | 13/22 |
| D. JSON | 18/19 | 18/25 | 10/12 | 3/10 | 9/14 | 18/20 | 13/22 |
| E. Markdown + elements | 17/19 | 22/25 | 9/12 | 4/10 | 10/14 | 17/20 | 15/22 |
| F. 3 images at once | 17/19 | 18/25 | 9/12 | 0/10 | 9/14 | 18/20 | 14/22 |
| G. one image after another | 18/19 | 20/25 | 9/12 | 0/10 | 5/14 | 19/20 | 15/22 |
| J. text, versions, steps, checks | 16/19 | 21/25 | 9/12 | 5/10 | 12/14 | 17/20 | 16/22 |
| K. J + look at the cited page | 15/19 | 19/25 | 8/12 | 4/10 | 12/14 | 19/20 | 14/22 |

What each reading keeps of the 71 pages (per cent of the printed words and numbers):

| reading | words | numbers | numbers on the 9 chart pages | seconds a page |
|---|---|---|---|---|
| classical OCR (on a laptop CPU) | 98 | 98 | 85 | 2.0 |
| Markdown | 99 | 98 | 83 | 3.2 |
| HTML | 94 | 93 | 41 | 6.5 |
| JSON | 99 | 100 | 98 | 5.0 |
| Markdown + elements | 100 | 100 | 100 | 5.8 |

OCR keeps the numbers of a chart but not which bar they belong to, so it answers 1 of 12 chart questions. The official HTML prompt asks for
headings, paragraphs, lists and tables only, and most chart values are then left out.

Whole pages or pieces: no clear difference (recall in the first three pages 93 to 99% for all 28 combinations). The full
tables, with all paired differences, are in `results/test/tables.md`.

### Questions that need a calculation: system L

Sums, differences, shares and "which is the largest" go wrong when a language model calculates. For these questions Patram writes an order (table, rows, columns, operation),
**DuckDB calculates** over the table that Patram read (`engines/cells.py`), and Patram writes the sentence. Each number used must stand in at least two of Patram's readings of the
page. If anything does not fit, system K answers as before. `python track2/run_tables.py --set final`:

| Questions about tables and charts | Patram alone | K | L = K + table engine |
|---|---|---|---|
| **final**, 26 questions, run once after freezing | 21 right, 4 wrong shown | 20 right, 3 wrong | **26 right, 0 wrong** (one with a wrong unit, see below) |
| first test, 51 questions, first run | 24 right, 23 wrong | 36 right, 3 wrong | 40 right, 6 wrong |
| first test after the repairs (questions seen) | | | 43 right, 2 wrong |
| the 100 questions of the main test (seen) | | 77 right, 6 wrong | 78 right, 6 wrong |

In its first version L was **worse** than K on the 100 main questions (73 right, 13 wrong): it counted rows when the question asked for a printed number. The first runs are kept in
`results/tables_test_first_run.json` and `results/tables_old_first_run.json`. The final questions use the same documents as the first test, with other cells, and we wrote them ourselves; 26 are few,
so 26 of 26 does not mean that L makes no mistakes.

**One of the 26 has a wrong unit.** The score compares the number only. We read all 26 answers: `tabfinal06` asks for units of electricity and L answers "Rs 110"; the number is right, the unit is not. The table engine
gave no answer there and system K answered. Patram alone wrote "110 units a month". With units counted, L has 25 of 26 right.

## System M: Hindi questions and rules

Two weaknesses of L were left: questions in Hindi, and amounts that a rule on another page changes ("Schools pay one quarter of the charge"). System M ([`t2/careful.py`](t2/careful.py)) adds:

- **Hindi, six voices.** Patram translates the question as a whole, word by word, and once more with the words of the pages found. Two searches, one of them over pages that Patram put into Hindi, look for the page.
  Six answers are made; one is given only if three agree, or if two agree and system L, which also looks at the picture, gives the same.
- **Rules.** Patram is asked twice whether a sentence of the document holds for this case. **Code reads the change from the words** ("40 per cent less" is 0.6) and calculates. Before, Patram wrote "800 * 40 / 100" for it.
- **Corrections.** If the answer stands in words that a corrigendum changes ("for 'Rs 220', read 'Rs 350'"), code puts in the new words.
- **Third reader.** If the text and the picture of a page disagree, a third reading decides.

We wrote three new sets of documents and questions. Each was fixed with hashes before Patram read a page (`fresh*/FROZEN.txt`) and **run once**. After each run we repaired the program, so the next set was needed.

| set, run once | questions | L right | L wrong shown | M right | M wrong shown |
|---|---|---|---|---|---|
| 1. market yard | 65 | 45 | 10 | 47 | 8 |
| 2. town office | 75 | 52 | 9 | 61 | 8 |
| 3. rules only (school, camp site, depot, health centre) | 40 | 27 | 7 | 31 | 5 |
| **all three** | **180** | **124 (69%)** | **26 (14%)** | **139 (77%)** | **21 (12%)** |
| of these in Hindi | 73 | 51 | 10 | 56 | 6 |
| of these with a rule, or with facts from two pages | 41 | 17 | 16 | 23 | 12 |

- **Set 1 did not show a gain** (+3 points, 95% interval -8 to +18). Our questions seen before had promised much more, because M was built on them. Set 2: +12 (+0 to +29). Set 3: +10 (+3 to +16).
- Of the 21 questions without an answer, M rightly said "not found" for 19, as L did.
- In set 3, 18 questions stand beside a rule that does not hold for them. M applied none wrongly.
- **What stays wrong.** 23 of 41 is weak: Patram often says that a rule does not hold when it does (transport for a second child, late payment). 12% wrong answers is above the 6% of the main test; these sets hold more rules.
- The table counts each set with the code of that day (`results/careful/first`, `second`, `third`). The code of today was repaired after set 3 too. On these same questions, now seen, it has 148 of 180 right and 16 wrong; do not take that as a test.

A question in English takes 1 to 5 seconds, one in Hindi about 13, because it is asked in six ways. On the truck circulars below M is no better than L (25 of 30 right for both; 3 wrong shown against 2).

```
python track2/run_careful.py --set fresh3 --from-cache    # also fresh2, fresh, seen: all from the saved answers
```

## System R: the rules one by one

System M looks at one rule at a time and stops at the first that seems to hold. System R ([`t2/rules.py`](t2/rules.py)), for questions about an amount:

1. Code collects every sentence of the document that changes an amount, also "Rs 40 less", "free of charge" and "one and a half times", and reads the change from the words.
2. Patram reads the printed amount from the pages **without** these sentences, four times (two wordings, two readings). Two must agree.
3. Patram judges each rule alone, in three wordings, and in two more where these leave it open. Three votes are enough. The wording that says yes most easily counts only if half of the words of the rule's condition
   stand in the question. A rule with a date or a number needs one in the question.
4. Code calculates. If the votes are divided and the rule would change the answer, no amount is given and the rule is shown.

| wording, 117 pairs of question and rule from sets 1 to 3, 24 of them hold | rules found | wrongly applied |
|---|---|---|
| "Does the case fulfil the condition?" | 13 | 0 |
| "Does this rule change the amount?" | 8 | 0 |
| "You are a clerk ..." | 12 | 2 |
| "Write why the rule holds or not" | 12 | 2 |
| "First write for whom, what and when" | 23 | 11 |
| the last one with the words compared by code, or three votes | 22 | 1 |

**Set 4** (library, buses, sports hall, laboratory, ferry; 5 documents, 60 questions) was written and fixed before R was written; the code was fixed before Patram read a page of it (`fresh4/FROZEN.txt`). Run once:

| set 4 | questions | M right | M wrong shown | R right | R wrong shown |
|---|---|---|---|---|---|
| all | 60 | 34 | 15 | **44** | **9** |
| English | 44 | 27 | 11 | 35 | 6 |
| Hindi | 16 | 7 | 4 | 9 | 3 |
| rules and two pages | 27 | 12 | 10 | 21 | 3 |
| not in the documents | 6 | 5 | 1 | 5 | 1 |

Right: +17 points (95% interval +7 to +24). Wrong answers shown: -10 (-16 to -3). Our aim was 80% of the rules questions and 6% wrong answers; we got 78% and 15%. The first run is kept in `results/careful/fourth`, with the code of that moment.

**Repairs after the run.** On 257 older questions, most of them without a rule, R was worse than M: 220 right against 227, 15 wrong shown against 11. It answered questions about the surcharge itself, about a difference, and about a
course that is in no document. Such questions now stay with M, and a printed amount that M did not find is given only if every word of the question stands on the page. The total of a bill is no longer added up by the table engine, because it is
printed. With the code of today:

| questions | n | M right | M wrong shown | R right | R wrong shown |
|---|---|---|---|---|---|
| set 4 | 60 | 34 | 15 | 42 | 9 |
| set 4, rules and two pages | 27 | 12 | 10 | 21 | 3 |
| sets 1 to 3 (used to build R) | 180 | 148 | 16 | 156 | 11 |
| older questions of this file (seen) | 257 | 227 | 11 | 227 | 11 |
| real truck circulars, test | 30 | 25 | 3 | 25 | 3 |

Right on set 4, M to R: +13 points (+5 to +22); wrong answers shown -10 (-16 to -3).

Why Patram alone is not enough here: asked whether a rule holds, its best wording found 23 of 24 rules that do, but also took 11 that do not. With code that looks for the words of the rule's condition in
the question, it found 22 of 24 and took 1. (These pairs come from sets 1 to 3 and were used to build R; the table above has all wordings.)

What stays wrong in set 4: a surcharge "between 10 pm and 5 am" applied at noon; the rebate of clubs for "the big hall" applied to its deposit; "3 kg parcel" translated from Hindi as "3-kilo pants"; milk, which is not in the price list, answered with
the price of another test.

A question with rules costs 10 to 30 more short calls of Patram.

```
python track2/run_careful.py --set fresh4 --from-cache              # R against M
python track2/run_careful.py --set fresh3 --rules --from-cache      # also fresh2, fresh, seen
```

## System V: a second reading

What was still wrong in set 4 had three causes: conditions (a night surcharge at noon), rules for somebody else (the rebate of clubs taken off a deposit) and Hindi. System V ([`t2/second.py`](t2/second.py)) adds to R:

1. **Conditions are compared by code.** Hours, months, weekdays, ages, areas, distances and numbers of a rule are read as intervals and compared with the question. A rule whose condition the question does not mention does not hold.
   A rule for "registered clubs" needs a club in the question.
2. **A second reader.** Patram reads the whole document and writes the thing, the printed row, the rules and the answer. Alone it is no better: it says "not found" far too often (133 of 240 right on sets 1 to 4, R 198).
   But where it and R give the same answer, 95 of 96 are right. Where they differ, three more short questions are asked and code counts. An answer that nobody confirms is withheld.
3. **Small checks.** A calculation must fit the words of its rule; "how heavy" is not answered with a price.
4. **Hindi** ([`t2/hindi_words.py`](t2/hindi_words.py), added after set 5). Patram translates again, now with the titles and table rows of the documents before it, and with what code reads from the Hindi: the day, the hour, numbers with a unit, persons,
   whether a price is asked for, and a list of about 140 everyday words. This question then goes the way of an English one.

**Set 5** (zoo, parking, day care, plant nursery, guest house, a training centre in Hindi; 70 questions) and **set 6** (museum, farm machines, ambulances, driving school, fish market, a cattle fair in Hindi; 66 questions) were each fixed before Patram
read a page, and the code was fixed before each run (`FROZEN.txt` in both folders). We wrote the questions of set 5 before the last small changes to the code of its run, and those of set 6 while the repair was being tried on sets 4 and 5.

| run once | n | R right | R wrong shown | V right | V wrong shown |
|---|---|---|---|---|---|
| **set 5, points 1 to 3 only** | 70 | 47 | 8 | **46** | **7** |
| English | 45 | 35 | 5 | 33 | 5 |
| Hindi | 25 | 12 | 3 | 13 | 2 |
| **set 6, points 1 to 4** | 66 | 49 | 7 | **54** | **1** |
| English | 40 | 31 | 4 | 31 | 1 |
| Hindi | 26 | 18 | 3 | 23 | 0 |
| rules and two pages | 26 | 15 | 5 | 20 | 1 |
| not in the documents | 8 | 7 | 1 | 8 | 0 |

**The first run failed.** On sets 1 to 4 the first V had raised R from 198 to 207 right and cut the wrong answers from 20 to 7; on set 5 there was no gain. The numbers on old questions had come from building on them. Four wrong answers of set 5 came from a rule
whose condition the question does not mention ("from the fifth night on" for one night); most lost Hindi answers came from the translation. Both were repaired, and set 6 was the test of that: right +8 points (95% interval +2 to +14), wrong answers
shown -9 (-16 to -3). The first runs are kept in `results/careful/fifth` (with the code of that moment) and `results/careful/sixth`. After set 6 one line was added, a lock so that two searches do not mix in the sample library; the answers of set 6 are the same.

With the code of today, on questions that were used to build V, so no test:

| questions | n | R right | R wrong shown | V right | V wrong shown |
|---|---|---|---|---|---|
| sets 1 to 5 | 310 | 245 | 28 | 272 | 6 |
| older questions of this file (seen) | 257 | 227 | 11 | 228 | 11 |
| real truck circulars, test | 30 | 25 | 3 | 25 | 1 |

What stays wrong in set 6: the hire for a farmer group was given without the rebate (the one wrong answer shown); a class of 36 pupils and an ambulance at night got no amount; six plain prices that stand on a page were not given.

An English question costs one to six more calls, a Hindi one about as many as before again.

```
python track2/run_careful.py --set fresh6 --from-cache              # R against V, also fresh5
python track2/run_careful.py --set fresh4 --second --from-cache     # also fresh3, fresh2, fresh, seen
```

## A public benchmark: finding the page in real reports

A sample of [ViDoRe V3](https://huggingface.co/datasets/vidore/vidore_v3_hr), subset HR (CC BY 4.0): 5 European Union reports, 161 pages, 83 English questions
whose relevant pages were marked by people. The five indexes were fixed before the first result (`results/FROZEN_vidore.txt`).

| index | nDCG@10 (95% interval) | difference to the first row | right page first | right page in the first 3 | recall@10 |
|---|---|---|---|---|---|
| classical OCR, whole page | 0.650 (0.589-0.705) | | 67% | 88% | 63% |
| classical OCR, pieces + title | 0.601 (0.538-0.658) | -0.088 to -0.009 | 55% | 88% | 60% |
| **Patram Markdown, whole page** | **0.663** (0.604-0.717) | -0.004 to +0.033 | 69% | 89% | 64% |
| Patram Markdown, pieces + title | 0.654 (0.597-0.706) | -0.034 to +0.044 | 60% | 87% | 65% |
| Patram Markdown + elements, pieces + title | 0.639 (0.584-0.690) | -0.048 to +0.028 | 57% | 84% | 65% |

**Patram is not shown to be better than OCR at finding the page.** This is what our own test says too (finding 1), now on documents we did not write.
Cutting pages into pieces does not help either. These are clean, digital PDF pages, which are easy for OCR. The benchmark says nothing about whether
the answer is right, which is where the formats differ in our own test. The next table looks at that, as far as code can judge.

**Answers on the public benchmark.** The reference answers are free text. We took the 20 questions whose reference answer has at most 40 words and holds a number that is not in the
question; this rule was fixed before any answer was made. Right means: all these numbers are in the answer, with at most 3 others.

| the answer is made from | right (95% interval) | wrong or incomplete answer shown | no answer | cited page is a relevant one |
|---|---|---|---|---|
| classical OCR text | 8 of 20 (20-65%) | 9 | 3 | 9 of 17 |
| Patram Markdown | 9 of 20 (25-70%) | 8 | 3 | 9 of 17 |
| Patram Markdown + elements | 9 of 20 (25-70%) | 8 | 3 | 10 of 17 |
| Patram looks at the 3 page images | 9 of 20 (25-70%) | 7 | 4 | 13 of 16 |
| Markdown + elements, checks, look at the cited page | 8 of 20 (20-60%) | 7 | 5 | 12 of 15 |

**So on these clean PDF pages our system is not better than plain OCR, and less than half of the answers are right.** 20 questions cannot show small differences. The gain of our own
test (52% to 78%) comes from scans, photos, tables and charts, and is not confirmed by a public set.

The first scoring run stopped with an error: three table answers had hit the length limit and had no closing tag. We changed one line in `t2/reading.py` so
that such a table is read up to where it ends. Whole tables are read as before, and the results of the 100 questions did not change.

```
python track2/benchmark_vidore.py --download --approved   # 14.55 MB
python track2/benchmark_vidore.py --run --from-cache      # the first table from the saved answers
python track2/benchmark_vidore.py --answers --from-cache  # the second table
```

**Worn pages and more answers (26 December 2026).** The same 161 pages, each drawn again as a scan, a phone photo or a forwarded picture with the function `wear` of our own test, and 66 questions scored by facts (20 of them asked before). The facts were taken from the
reference answers and fixed before any new answer was made (`results/FROZEN_worn.txt`). `python track2/benchmark_worn.py --score --from-cache`:

| pages | read by | nDCG@10 (95% interval) | right page in the first 3 | right | wrong or incomplete | no answer |
|---|---|---|---|---|---|---|
| clean | classical OCR | 0.650 (0.589-0.705) | 88% | 26 of 66 | 29 | 11 |
| clean | Patram Markdown | 0.663 (0.604-0.717) | 89% | 28 of 66 | 28 | 10 |
| clean | Patram Markdown + elements | 0.643 (0.581-0.696) | 88% | 29 of 66 | 30 | 7 |
| worn | classical OCR | 0.648 (0.589-0.703) | 86% | 28 of 66 | 26 | 12 |
| worn | Patram Markdown | 0.668 (0.609-0.721) | 90% | 29 of 66 | 28 | 9 |
| worn | Patram Markdown + elements | 0.655 (0.596-0.708) | 89% | 29 of 66 | 27 | 10 |

We made this test because we expected Patram to win on worn pages. It did not: every interval of the difference in right answers holds zero.

## Real circulars about trucks, half of them in Hindi

The application brings goods in by truck, so its library should hold the rules for trucks. We took four official documents from India (links in `transport/sources.json`):
the axle weights of 2018 (Hindi and English), the e-way bill rules of 2018 (16 pages, Hindi), GST circular 64 of 2018 and the price of diesel in Delhi of November 2026.
22 pages, not written by us. We wrote 8 questions for development and 30 for the test, 7 of the 30 in Hindi, and fixed them before any run (`transport/FROZEN.txt`; the code was fixed before the test).

| test, run once | right | wrongly "not found" | wrong answer shown |
|---|---|---|---|
| 24 questions with an answer | 19 (English 15 of 18, Hindi 4 of 6) | 3 | 2 |
| 6 questions without an answer | 6 | | 0 |

**The two wrong answers.** An e-way bill counts as accepted after 72 hours; it said 24, with a Hindi page as its source. For a drive of 350 km the bill is valid for 4 days; it said 7.
The development questions were 8 of 8 right at the end, after repairs made on them, so 19 of 24 is the number to expect. 30 questions of our own on four documents are few.

What had to change for Hindi pages (`t2/shelf.py`): Patram translates each Hindi page once, only to FIND it; the answer comes from the Hindi text, because numbers changed in translation.
If the normal way gives no answer, the best three pages are asked one by one. A calculation from a Hindi page is not shown.

```
python track2/run_transport.py --fetch           # gets the documents from their publishers (asks nothing of Patram)
python track2/run_transport.py --split test      # reads and answers; needs a key
```

The PDFs, their pages and Patram's copies of the text are not in this repository, because their publishers did not all allow it. So this table, unlike the others, cannot be worked out again
without a key. The answers are in `results/transport`. These documents are old: the e-way bill rules have changed since 2018. Do not use them as advice.

**Your own documents.** In the application, the page **Archive** takes PDFs, scans and photos by upload, by API or from a folder or server in the network: [`suite`](../suite/README.md).

## Which one to use

- **The application and `ask.py` use V**, which grew out of R and M. The advice below compares the simpler systems of the main test.
- Use **K** where a wrong answer costs money or trust: 6 wrong answers in 100, and 22 of the 80 answerable questions are not answered correctly.
- Use **J** where the clerk checks the cited page anyway.

## What goes wrong

- **Translation of Hindi.** We read the 22 translations: in 11 the meaning changed. "Buffalo" became "horse", "river fair" became "river flood",
  "2 kilowatt" became "2 kilometers away", "kabaddi" became "football". The kabaddi question got a confident wrong number (220 boys, for football), and no check catches
  that, because the checks also use the translated question.
- **An engine for the sounds of words did not help.** Loanwords are spelled in Hindi as they sound, so code can find "kilowatt" and "kabaddi" in the library by their sound and put them into the
  question before Patram translates (`t2/hindi.py`). We wrote 40 new Hindi wordings of English test questions and ran them once (`python track2/run_hindi.py --split test --from-cache`):

  | the question is | right page first | right | wrong answer shown |
  |---|---|---|---|
  | translated by Patram | 68% | 21 of 40 | 5 |
  | translated by Patram with the sound engine | 65% | 21 of 40 | 8 |
  | the English original (upper limit) | 97% | 36 of 40 | 3 |

  So the reading and the search work; the translation loses 15 of 40 answers. The engine is not used. Two other open models ran on a GPU
  on 25 December 2026 (`python track2/compare_open.py results/open_weights`). Finding the page, 37 of the 40 new Hindi questions that have one:

  | way | right page first | right page in the first 3 |
  |---|---|---|
  | word search, translated by Patram | 57% | 76% |
  | word search, translated by opus-mt-hi-en | 57% | 78% |
  | **Param 2 Embedding, no translation** | **84%** | **97%** |

  So another translator does not help, and BharatGen's own embedding model does: it finds the page from the Hindi question itself. On English it equals word search (89% against 87%, 61 questions). It needs a GPU and is
  **not in the application**. System M gets close without it: 30 of the 40 questions right (they were used to build M), against 14 for L.
- **A correction read as a replacement.** For the correction to the hall booking rules, Patram gave the number of the rules under "replaces", not
  "corrects". The code then swapped the rules for the one-page correction, and three questions about the halls lost their page.
- **Answers that need a rule from another page.** Best result of A to K: 6 of 10. Limits ("at most 2 hectares") and doubled rates are often not applied. System M is better, but far from done (above).
- **The nearest thing instead of "not found".** Asked for the bicycle rate, it gives the motor cycle rate, with a correct quote. K also makes this mistake.
- **The second look is not always right.** In K it held back five answers that were correct in J, and five that were wrong.
- **Strict scoring.** A few answers counted as wrong are close, for example "June to September" for "15 June to 30 September" and "0.80" for "80 per
  cent" (two of the six wrong answers of K). We did not change the scoring after seeing them.

## The open weights against the hosted API

10 pages and 30 questions again with `bharatgenai/Patram1.5-7B` on our own GPU: 9 of 10 pages are the same to the letter; 24 of 30 answers have the same content (18 the same to the letter). Short answers written freely vary
more than copied values: the tables above belong to the hosted API, and a run on one's own GPU can differ by some answers.

## Known limits

- The documents are synthetic and were written by the same author as the system. Real circulars are longer, denser and messier, so expect lower
  numbers. Classical OCR also does better on our pages than it would on bad scans.
- The library is small (71 pages). Finding the page is therefore easy, and differences between formats in search could appear in a larger one.
- Most intervals are 15 to 30 points wide. Types with 10 to 14 questions show a direction, not a proof.
- An embedding model was tested for finding the page only, not for the answers. The baseline for reading is one OCR engine.
- In the main test, pages are in English and only the questions are in Hindi. Hindi pages were tested on two documents only (30 questions, above). Pages in other Indian languages were not tested; questions in five others were, in the application (main README).
- Seconds depend on the load of the hosted service, which other jobs were using at the same time.
- The public benchmark is a sample of one subset in English; 66 of its 83 questions could be scored.

## Sources and licences

Prompts for reading: https://bharatgen.com/blogs/introducing-patram-1-5/ (read 23 December 2026). Documents and questions: written for this
project, no real persons or offices. Everything sent to the hosted model was synthetic, except the 161 published pages of the ViDoRe sample (CC BY 4.0) and the 22 pages of the four official documents about trucks, and public court rulings about e-way bills (`suite/rulings/sources.json`).
