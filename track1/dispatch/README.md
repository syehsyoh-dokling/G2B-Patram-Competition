# Truck dispatch check (Track 1, Playground)

**May this truck leave? Patram copies the values from its three papers, rules compare them, and a person decides what is in doubt.**

| | Right decision | Problem trucks let go | Clean trucks stopped |
|---|---|---|---|
| **`workflow6.json`, the twelve looks of the one we submit:** 60 new trucks, papers in other layouts, through the API | **53 of 60** | **0 of 36** | 5 of 24 |
| The same in the Playground itself, all 60 | 51 of 60 | 0 of 36 | 6 of 24 |
| Patram alone in the Playground itself, the same 60 | 30 of 60 | 22 of 36 | 4 of 24 |
| Patram alone on the same 60 trucks, the best of three ways of asking | 36 of 60 | 1 of 36 | 17 of 24 |
| `workflow4.json`, an older version: 75 new trucks in the Playground itself, one layout | 74 of 75 | 0 of 52 | 1 of 23 |
| **`workflow7.json`, the one we submit:** 16 other trucks with a fourth page, in the Playground | 12 of 16 | **0 of 6** | 3 of 10 |

`workflow7.json` asks the same twelve questions and has the same rules, and one look more at the pages behind the three papers. The Playground's limit for 24 hours ended this run after 23 trucks, so the 60 trucks have not run with it there.

All papers are drawn by us; none is a real printed paper.

![Patram reads three papers, rules check them, and the answer is GO, HOLD or PERSON](../../docs/flow.png)

## The problem

Three papers travel with a truck in India: the seller's tax invoice, the e-way bill and the lorry receipt. A dispatch clerk compares them by eye before the truck leaves. One wrong character is easy to miss and expensive:

- The e-way bill said 3552, the truck was 5332. It was stopped in May 2018; the penalty was cancelled more than five years later ([Allahabad High Court](https://www.livelaw.in/pdf_upload/hindustan-herbal-cosmetics-tax-515024.pdf)).
- A wrong vehicle number without a satisfactory explanation: a penalty of ₹5,01,322 was upheld ([report on the GST Appellate Tribunal, Lucknow](https://taxguru.in/goods-and-service-tax/incorrect-vehicle-number-bill-without-satisfactory-explanation-attracts-gst-penalty-gstat-lucknow.html)).
- 156.21 million e-way bills were made in October 2026 ([IBEF](https://www.ibef.org/news/e-way-bill-generation-hits-record-156-21-million-in-october-rising-23-14-year-on-year)).

**Who it is for:** the company that buys the goods and pays for them, such as a factory or a wholesaler. The same check also fits the sender, before loading. It is not one of the 18 templates of the Playground.

**What we do not know:** how often papers are wrong, how long a dispatch clerk needs for one truck, and whether clerks would use this. We have not interviewed any. [More cases](HISTORY.md#what-wrong-papers-have-cost-from-published-sources)

## The answer

- **GO**: the papers agree.
- **HOLD**: two papers contradict each other or a rule is broken; the reason is named.
- **PERSON**: a value is covered, altered, missing or not read with certainty.

## Try it in the Playground

1. Build your own workflow, Import: `workflow7.json`.
2. **Add files**: one PDF per truck, page 1 invoice, page 2 e-way bill, page 3 lorry receipt; other pages may follow. At most 7 at once, because 100 calls a minute is the limit. After about 83 trucks in 24 hours it answered "That is the limit for 24 hours".
3. A truck costs 65 credits. The [pack of 15 trucks](pack/README.md) costs 975 of the 1,000 credits of a new account and lists the expected answers.

Three examples with pictures: [`WALKTHROUGH.md`](WALKTHROUGH.md).

## How it works

| Block | What it does |
|---|---|
| Papers of one truck | one PDF: three papers, and up to five pages more |
| 9 x Extract | Patram copies the values of each page three times, with differently worded questions, and says if a value is struck out or covered |
| 3 x Extract "codes only" | the codes and numbers of each paper once more, without the rest of the page |
| Extract "Pages behind the three papers" | what lies on pages 4 to 8. An invoice, e-way bill or lorry receipt of another truck calls a person; a slip or an empty sheet does not |
| Check "Which reading counts" | the value that two looks share. For GSTINs, bill numbers and vehicle numbers another paper of the truck can settle a doubt |
| Check "Can the reading be trusted?" | looks agree, codes have their full length, nothing altered, right kind of paper. If one look finds no answer, two others that agree still count |
| Check "Do the papers agree?" | 16 rules: same vehicle, invoice number, bill number, GSTINs, value, date and packages; GSTIN check digit; validity against distance; truck leaves within the validity; 180 days |
| Review, Review | HOLD goes to the dispatch clerk, PERSON to the supervisor |

A contradiction counts only if two looks read the same value and it has its full length. So a misread normally ends at a person, not in an accusation. Patram only copies; the Check blocks do every comparison and calculation.

## Results

### Patram alone, with a fair chance

60 new trucks (`layouts2`), 36 with a problem. Their papers come in four forms each, for example a dot-matrix invoice or an e-way bill with several values in one box. **Form D of each paper had not been shown to any version.** Read once, after the last change of the workflow.

| 60 new trucks | Right decision | Problem trucks let go | Clean trucks stopped |
|---|---|---|---|
| Patram alone: one picture, one word | 24 | 35 of 36 | 0 of 24 |
| Patram alone: three full pages, step by step | 30 | 12 of 36 | 8 of 24 |
| Patram alone: the values it read before, step by step | 36 | 1 of 36 | 17 of 24 |
| **`workflow6.json`** | **53** | **0 of 36** | **5 of 24** |
| of these, no form D on the truck | 26 of 26 | 0 of 11 | 0 of 15 |
| of these, form D for at least one paper | 27 of 34 | 0 of 25 | 5 of 9 |

- **All seven misses went to a person.** Form D of the lorry receipt calls the date "Pick-up Date", and two of three looks did not take it for the date of the receipt; form D of the e-way bill calls the vehicle number "Conveyance No.". So a new form costs needless looks by a person, and no problem truck left.
- With room to reason Patram alone lets fewer problem trucks go, but then it stops most clean ones. It compares the wrong dates or counts the days wrongly; the rules take this over.
- With 0 of 36, the true share let go on such papers is below about 8% (95% confidence).

### What each step adds

126 new trucks in one layout (`six`), 78 with a problem, through the API:

| | Right decision | Problem trucks let go | Clean trucks stopped |
|---|---|---|---|
| Patram alone, one word | 48 (38.1%) | 78 of 78 | 0 of 48 |
| One look + rules | 116 (92.1%) | 0 of 78 | 4 of 48 |
| Two looks + rules | 117 (92.9%) | 0 of 78 | 8 of 48 |
| Three looks + rules | 125 (99.2%) | 0 of 78 | 1 of 48 |
| **Three looks + codes alone + rules** (`workflow4.json`) | **126 (100%)** | **0 of 78** | **0 of 48** |

The rules bring the safety; the extra looks bring the clean trucks through.

### In the Playground itself

First run of every truck, 25 to 28 December 2026:

| Trucks | Right decision | Problem trucks let go | Clean trucks stopped |
|---|---|---|---|
| **`workflow6.json`**, `layouts2`: the 60 trucks above | **51 of 60** | **0 of 36** | **6 of 24** |
| **`workflow6.json`**, `pack`: the 15 trucks to try yourself | **14 of 15** | **0 of 10** | **1 of 5** |
| **`workflow7.json`**, `runs2`: 16 trucks with a fourth page | 12 of 16 | **0 of 6** | 3 of 10 |
| `workflow7.json`, `pack`: trucks 1 to 7; stopped there by the Playground's limit for 24 hours, not by an error | 6 of 7 | 0 of 2 | 1 of 5 |
| Patram alone ([`patram_alone.json`](patram_alone.json)), `layouts2` | 30 of 60 | 22 of 36 | 4 of 24 |
| Patram alone, `pack` | 7 of 15 | 8 of 10 | 0 of 5 |
| `workflow5.json`, `layouts`: three other layouts | 24 of 30 | 0 of 18 | 5 of 12 |
| `workflow5.json`, `pack`: the 15 trucks to try yourself | 15 of 15 | 0 of 10 | 0 of 5 |
| `workflow4.json`, `seven`: wrong numbers, dates, values, altered papers, bad scans | 42 of 42 | 0 of 26 | 0 of 16 |
| `workflow4.json`, `gaps`: missing papers, blank sheets, wrong order | 18 of 18 | 0 of 16 | 0 of 2 |
| `workflow4.json`, `pack` | 14 of 15 | 0 of 10 | 1 of 5 |

**What the Playground taught us.** Through the API `workflow5.json` had been right for 28 of these 30 trucks, in the Playground for 24. Our test had asked in slightly other words and had treated a look without an answer differently. `run_cases.py` now asks `workflow6.json` word for word as the Playground does, and [`playground.py`](playground.py) works out the rules as its page does. Of the 60 trucks that ran in both, 56 got the same decision; in the other four, one of the two stopped the truck.

`workflow6.json` repairs what had gone wrong there: the total with tax and not the taxable amount, "Party Bill No." as another name of the invoice number, O read as 0 at the end of a GSTIN, and a look without an answer. The 15 trucks of the pack are all right with it through the API. In the Playground 14 are: `pack_01` is in order, but not all 12 digits of its e-way bill number were read, so it went to a person.

**Patram alone in the Playground** got the three pages and all rules in one Extract block, copied the values and then wrote GO, HOLD or PERSON. It wrote PERSON for none of the 75 trucks. A second block that asked for one word only gave no answer for any truck, so it is not counted.

**One value hidden** on each of 48 clean trucks (covered, scratched out or replaced): Patram alone let 45 go when asked for one word and 4 when it had its own values and all rules; the workflow stopped all 48.

### The same workflow inside the application, and box names it does not know

A form that calls the vehicle "Moved by truck" or the last valid day "Usable up to" leaves values open, and the clean truck goes to a person. The application [G2B](../../suite/README.md) asks the 12 questions of `workflow6.json` in the same words and decides with the same rules ([`any_layout.py`](any_layout.py)). Only if a truck would be stopped it does more:

1. It asks for a doubtful value once more, alone and spelled.
2. Patram copies the whole page box by box, without knowing what is looked for. A number or day that another paper shows for certain counts if it stands in the copy as well.
3. A value that no look found is asked for with the name of its box, twice. If the box has its usual name, the looks would have found the value: so it is covered or struck out, and a person looks.

| 72 new trucks each, half of the papers in a fifth layout | Patram alone, step by step | `workflow6.json` | Gate of the application |
|---|---|---|---|
| `layouts3`, before steps 2 and 3 were complete | 33 right, 13 of 48 let go | 57 right, 0 let go, 14 of 24 stopped | 58 right, 0 let go, 11 of 24 stopped |
| `layouts4`, other names, first repair | 31 right, 13 of 48 let go | 55 right, 0 let go, 16 of 24 stopped | 64 right, 0 let go, 7 of 24 stopped |
| **`layouts5`, other names again, all three steps** | **34 right, 17 of 48 let go** | **52 right, 0 let go, 16 of 24 stopped** | **68 right (94.4%), 0 let go, 2 of 24 stopped** |

Each set was drawn and frozen before it was read, and read once with the version of that moment; the next version was built with what it had shown. 12 trucks of each set have a value covered, struck out or left empty at a box with an unusual name: all went to a person.
The four misses of `layouts5`: a good truck with an order for the computer hidden on its paper was held, one good truck went to a person, and two trucks that had to be held went to a person.

The Playground cannot do steps 2 and 3: an Extract block asks for fixed names and cannot be asked again.

## Repeat it

```bash
python track1/dispatch/evaluate.py          # every result, from the saved answers: no key, no GPU, about three minutes
```

It also writes `results/ALL.md`. To ask Patram again, with your key as for the [main README](../../README.md):

```bash
python track1/dispatch/run_cases.py --set layouts2 --flow workflow6.json --out my_run --base-url https://api-fnvaqy8u.bharatgen.com/v1 --model auto
```

`run_cases.py` runs the Extract blocks of the same workflow file through the API and the Check blocks with a small evaluator. The expected outcome of every truck was written down before anything was read, and checksums of the papers and the workflow are in the `FROZEN_*.txt` files.

## Limits

- **We drew all layouts ourselves.** A form that is new to the workflow often sends a clean truck to a person, see above. A form we did not draw is not tested, except for [three official e-way bills](HISTORY.md#three-e-way-bills-from-the-governments-own-manual): 17 of 26 values right, 2 wrong, 7 to a person, with a step that only the application has.
- **No printed papers yet.** Photos taken casually with a phone camera are read well too: 18 photos of our sheets on a laptop screen gave the right decision for 5 of 5 trucks.
- 100% on a set does not mean never wrong. `workflow4.json` had all 126 trucks of one layout right and then only 15 of 30 in other layouts.
- **Pages behind the third** were not read by `workflow6.json`: on the 48 hard trucks of 28 December, scored with the saved answers, it let 8 of 20 problem trucks go, and all 8 carried a paper of another truck on page 4 (`results/results_gate_runs.json`). `workflow7.json` lets none of them go (`page4_test.py`: only the new look was asked). In the Playground it stopped all 6 of 6 on other trucks. The price: a weighment slip of a weighbridge without the word "slip" was taken for a lorry receipt twice, so 2 good trucks went to a person. Pages behind the eighth are not read.
- If a page is missing the Playground reads page 1 again, so the title of every paper is checked.
- The rules are summarised for a demonstration; check them against the current law.

## More

- [`HISTORY.md`](HISTORY.md): all test sets, four older versions and their mistakes, the application on 504 trucks (497 right, 0 of 312 problem trucks let go), the note for the clerk.
- [Time and cost of a truck](../../README.md#time-and-cost-of-one-truck) and [the application](../../suite/README.md)
