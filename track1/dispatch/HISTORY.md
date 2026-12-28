# Track 1: all tests, older versions and their mistakes

The short version is in the [README](README.md). Here is everything, in the order in which it happened to be written, the newest results first. `python track1/dispatch/evaluate.py` works out all numbers again.

## Test cases

All papers are synthetic: names say SYNTHETIC and each page has a banner. The expected outcome is part of the plan of each case
and is written to `expected.csv` before anything is read. Damage: photocopy, tilt, phone photo, fading, blur, handwriting-style font, Hindi labels.
Hard cases that must pass: exactly 200 or 400 km, last valid day, spaces in the vehicle number, a harmless stamp, an instruction printed on the page.

| Set | Trucks | Use |
|---|---|---|
| `dev` | 18 | building the workflow |
| `test` | 42 | read once with the first frozen version (`results/workflow_v1.json`) |
| `final` | 42 | result of `workflow.json`: new papers, made after its last change; checksums in `FROZEN_final.txt` |
| `three`, `four` | 42 + 42 | first tests of `workflow3.json`; their mistakes were then used to repair it |
| `five` | 42 | result of `workflow3.json` in the Playground: new papers, made after its last change; checksums in `FROZEN_five.txt` |
| `six` | 126 | result of `workflow4.json` through the API: the plan of `test` three times with new values (seed 88651), made after its last change; checksums in `FROZEN_six.txt` |
| `seven` | 42 | result of `workflow4.json` in the Playground itself: new papers, made after its last change (`FROZEN_seven.txt`) |
| `gaps` | 18 | a paper is missing, a sheet is blank, the papers lie in another order, or there is a fourth page; read once (`FROZEN_gaps.txt`) |
| `hidden` | 48 | the 48 clean trucks of `six` again, one important value covered, scratched out or replaced on each; read once (`FROZEN_hidden.txt`): Patram alone let 45 go, the workflow stopped all 48: all to a person with our evaluator, 44 to a person and 4 on HOLD with the formulas of the Playground |
| [`pack`](pack/README.md) | 15 | **to try it yourself**: all 15 trucks cost 975 of the 1,000 credits of a new account |
| `layoutdev` | 12 | three other layouts of each paper, used to build `workflow5.json` |
| `layouts` | 30 | **result of `workflow5.json`**: the same three layouts with new values, companies and mixes; read once, after its last change (`FROZEN_layouts.txt`). Afterwards used to build `workflow6.json` |
| `layouts2` | 60 | **result of `workflow6.json`**: new papers in the three layouts and in a fourth, form D, that no version had seen (seed 270311); read once, after its last change (`FROZEN_layouts2.txt`) |

**Two limits of these tests.**

- **We drew all layouts ourselves.** The sets up to `hidden` have one form of invoice, of e-way bill and of lorry receipt. `layoutdev` and `layouts` have three others for each paper, `layouts2` a fourth, and `layouts3` to `layouts5` a fifth. A layout that we did not draw is not tested, except for the three official bills below.
- **No printed papers yet.** Photo, blur and photocopy are drawn effects. Photos taken casually with a phone camera are read well too: 18 photos of our sheets on a laptop screen, tilted and with stripes, gave 124 of 125 values right at the first look and the right answer for 5 of 5 trucks, 3 of them with a problem. The one misread, a missing letter in a GSTIN, was settled by the later looks. A struck out number is not counted as a value.

`final` has 16 GO, 19 HOLD and 7 PERSON. It follows the same plan of cases as `test`, with new values, and its invoices print the place of supply.

## Results

### From `workflow6.json` to `workflow7.json`, 28 December 2026

`workflow6.json` reads pages 1 to 3, so a paper of another truck on page 4 went unseen. `workflow7.json` adds one Extract block for pages 4 to 8 and one rule. Nothing else changed (`tests/test_workflow7.py`). A PDF with three pages has no page 4; the Playground then reads page 1 again, and the truck's own invoice is known by its number.

| | `workflow6.json` | `workflow7.json` |
|---|---|---|
| `runs`, 48 hard trucks, saved answers and the new look through the API: right | 31 | **39** |
| the same: problem trucks let go | 8 of 20 | **0 of 20** |
| the same: clean trucks stopped | 4 of 28 | 4 of 28 |
| `layouts2`, 60 trucks, the same way: right, let go | 53, 0 of 36 | 53, 0 of 36 |
| `pack`, 15 trucks, the same way: right, let go | 15, 0 of 10 | 15, 0 of 10 |

**In the Playground**, frozen before (`FROZEN_page4.txt`), 16 trucks of `runs2` with a fourth page: 12 right, **0 of 6 foreign papers let go**, 3 of 10 good trucks stopped. Two of these had a weighment slip headed only with the name of the weighbridge, which Patram called a lorry receipt; on the third, not all 12 digits of a number were read. One of the six was held for such a number and named the foreign paper as well. Two trucks were run again because the Playground had answered "busy". After seven trucks of the pack it answered "That is the limit for 24 hours". So all 60 trucks of `layouts2` have run there with `workflow6.json` only.

### From `workflow5.json` to `workflow6.json`, 27 December 2026

`workflow5.json` ran in the Playground for the first time on the 30 trucks of `layouts`: **24 right, 0 of 18 let go, 5 of 12 clean trucks stopped.** The API had said 28 right. The six wrong trucks got the same six decisions in a second run. Why:

| What happened | Trucks | What `workflow6.json` does |
|---|---|---|
| the e-way bill prints a taxable amount and a total; the first and third look took the taxable one | 04, 09, 27 | the question asks for the total with tax |
| a lorry receipt calls the invoice number "Party Bill No."; one look found nothing, another took the number of the receipt | 03, 04, 27 | the question names it |
| a GSTIN ends in ZO and was read as Z0 | 07, 12 | O and 0, or Z and 2, at the last two places count as the same, if the first 13 characters are the same and one of the two numbers is valid. Any other difference still goes to a person |
| one look without an answer made a rule unknown, although two others agreed | 03, 04, 27 | such a look counts as an answer that no other shares. Dates and distance on the e-way bill and the date of the lorry receipt stay strict, because no other paper confirms them |

**Why our own test had been too kind:** `run_cases.py` asked in slightly other words than the Playground. `playground.py` now holds its words, copied from the log of a run, and its arithmetic, written again from the behaviour of its Check block. With the values read in the Playground it gives the same decision and the same number of reasons for all six trucks (`tests/test_workflow6.py`).

**60 new trucks (`layouts2`), frozen before the first reading:**

| | Right outcome | Problem trucks let go | Clean trucks stopped |
|---|---|---|---|
| Playground, all 60 | 51 of 60 | 0 of 36 | 6 of 24 |
| Patram alone, Playground, all 60 | 30 of 60 | 22 of 36 | 4 of 24 |
| API, all 60 | 53 of 60 | 0 of 36 | 5 of 24 |

- Trucks 01 to 32 ran on 27 December, 33 to 60 on 28 December at 19:50, because the Playground had answered "That is the limit for 24 hours". Patram alone ran on 28 December.
- 56 of the 60 trucks got the same decision in both; in the other four one of the two stopped the truck. One of these was a HOLD on a truck in order: the e-way bill number on the lorry receipt was misread.
- All misses in the API have form D of the lorry receipt or the e-way bill. Two of the three looks ask for a "Booking Date", the words of form B, and did not take the "Pick-up Date" of form D; the first look, without those words, did. So naming the label of one form can hurt on another. We found this after the test and left the workflow as it was.
- `baseline.py` and `evaluate.py` learned the new set after the freeze; the workflow, `run_cases.py` and `playground.py` did not change.

### Papers in other layouts

Three new forms of each paper, mixed freely: an invoice like the one of a common accounting program with dates like 07-Oct-26, a modern one and a dot-matrix one, with several lines of goods and CGST and SGST; an e-way bill as the portal prints it, with several values in one box, a detailed print and a slip; a lorry receipt as a wide table, with boxes, and in handwriting style ("G.R.", "bilty").

**30 new trucks (`layouts`), read once through the API on 26 December 2026:**

| 30 new trucks, 18 with a problem | Right outcome | Problem trucks let go | Clean trucks stopped |
|---|---|---|---|
| Patram alone: three pages in one reduced picture, one word | 12 | 18 of 18 | 0 of 12 |
| Patram alone: three full pages, step by step | 19 | 3 of 18 | 4 of 12 |
| Patram alone: the values it read before, step by step | 13 | 1 of 18 | 10 of 12 |
| `workflow4.json` | 15 | **0 of 18** | 11 of 12 |
| **`workflow5.json`** | **28 (93.3%)** | **0 of 18** | **1 of 12** |

- We had aimed at 29. The two misses do not let a truck go. On a blurred invoice `6ZO` in a GSTIN was read as `620` at all four looks, so a clean truck goes to a person. On a torn lorry receipt Patram took the number of the receipt for the invoice number, so the truck is held instead of shown to a person.
- **Why `workflow4.json` failed:** it knew no year of two digits, no "goods receipt" or "bilty", took a company name for the title, and copied a whole box with the vehicle number and other numbers in it.
- **What we changed:** the questions say what belongs to a value and what does not. For a date with a short year Patram writes the date a second time in full, and a rule takes it only if day, month and the two digits of the year are the same. Asked to write four digits directly, Patram turned day and month around on many papers.
- With 0 of 18, the true share let go on such papers is below about 15%.
- `run_cases.py` differs from the checksum in `FROZEN_layouts.txt` by one word: afterwards the set `hidden` was added to the names it accepts.

**The older trucks with `workflow5.json`,** read again to see that nothing got worse: `six` 126 of 126, `test` 42 of 42, `gaps` 18 of 18, `pack` 15 of 15; `hidden` 48 of 48 sent to a person. All of these had been read before by an older version, so this is a check and not a new result.
All outcomes were computed a second time with the formula functions of the Playground's own page. They are the same for 287 of 291 trucks. The other four are in `hidden`: the total of the invoice is covered, two of three looks wrote down the same invented total, and the Playground would answer HOLD where our evaluator says PERSON. The truck stays in both cases. The same four differ with `workflow4.json`.

### Patram alone, with a fair chance

Until 26 December we compared with one word about one reduced picture. That was too weak, so we asked again, with all rules written out and room to reason (`baseline.py`):

| 126 trucks of `six`, 78 with a problem | Right outcome | Problem trucks let go | Clean trucks stopped |
|---|---|---|---|
| One reduced picture, one word | 38.1% (48) | 78 of 78 | 0 of 48 |
| Three full pages, step by step | 38.1% (48) | 6 of 78 | 46 of 48 |
| The values it read before, step by step | **67.5%** (85) | 7 of 78 | 19 of 48 |
| `workflow5.json` | **100%** (126) | **0 of 78** | **0 of 48** |

**With room to reason Patram alone lets far fewer problem trucks go: 6 or 7 of 78 instead of all.** But it then stops many clean ones. Given three pages at once, it often says that the invoice date, the buyer's GSTIN or the packages are missing although they are printed. Given the right values, it compares the wrong two dates or counts the days wrongly. This is what the rules take over.

### The version before it: `workflow4.json`, one layout

**`workflow4.json` in the Playground itself, 42 new trucks (`seven`), each run once on 25 and 26 December 2026: 42 right (95% confidence: at least 93.1%), none of the 26 problem trucks let go, none of the 16 clean trucks stopped**
(`playground_seven.csv`).

All new trucks that this version has decided in the Playground, first run of each:

| Set | Right outcome | Problem trucks let go | Clean trucks stopped |
|---|---|---|---|
| `seven`, the plan of cases | 42 of 42 | 0 of 26 | 0 of 16 |
| `gaps`, missing papers, blank sheets, wrong order | 18 of 18 | 0 of 16 | 0 of 2 |
| `pack`, to try it yourself | 14 of 15 | 0 of 10 | **1 of 5** |
| together | **74 of 75** | **0 of 52** | **1 of 23** |

- **The one miss:** `pack_01` is clean, but in the Playground Patram does not read all 12 digits of the e-way bill number on its lorry receipt, although it is printed clearly. The truck goes to a person. Through the API the number is read right.
- **The same again?** The first 12 trucks of the pack were run a second time a few minutes later: 12 of 12 decisions are the same, also the miss. The last three met the limit of 1,000 calls in 24 hours.
- With 0 of 52, the true share of problem trucks let go is below about 6%.

**`workflow4.json`, 126 new trucks (`six`), read once through the API on 25 December 2026: 126 right (95% confidence: at least 97.1%), none of the 78 problem trucks let go, none of the 48 clean trucks stopped.**

The same papers, decided with more and more of the workflow (`python track1/dispatch/stages.py`):

| 126 new trucks, 78 with a problem | Right outcome | Problem trucks let go | Clean trucks stopped |
|---|---|---|---|
| Patram looks at the three papers in one picture and decides | 38.1% (48) | 78 of 78 | 0 of 48 |
| One look at each paper + rules | 92.1% (116) | **0 of 78** | 4 of 48 |
| Two looks (`workflow.json`) | 92.9% (117) | **0 of 78** | 8 of 48 |
| Three looks (`workflow3.json`) | 99.2% (125) | **0 of 78** | 1 of 48 |
| **Three looks + codes alone (`workflow4.json`)** | **100%** (126) | **0 of 78** | **0 of 48** |

- **This does not mean it is never wrong.** On the 210 older trucks it was built on, 6 outcomes are still wrong (204 right; 4 of 80 clean trucks stopped, 2 of them held; none of 130 problem trucks let go).
  With 0 of 78, the true share let go is below about 4%.
- The rules bring the safety, the extra looks bring the clean trucks through. A second look alone stops more trucks, because it finds doubts and cannot settle them.
- This table is from the API, because the simpler stages were not run in the Playground. The Playground answers slightly differently now and then (`pack_01` above).
- It costs 11 Patram calls (55 credits) for a truck instead of 9; `workflow5.json` costs 12 (60 credits).

### Missing papers, blank sheets, wrong order

In the sets above every PDF has its three papers. `gaps` has not: 18 new trucks, read once through the API on 26 December 2026 with the same `workflow4.json`.

| 18 trucks, 16 with a gap | Right outcome | Problem trucks let go | Clean trucks stopped |
|---|---|---|---|
| Patram looks at the papers and decides | 11.1% (2) | 16 of 16 | 0 of 2 |
| **The workflow** | **100%** (18) | **0 of 16** | **0 of 2** |

- All 16 go to a person, and the red line names the paper: "This paper is the lorry receipt" fails when it is not there.
- **The Playground does not say that a page is missing.** If a block asks for page 3 of a PDF with two pages, it reads page 1 again (we found this in the code of its page).
  The invoice is then read as if it were the lorry receipt. That is why the title of every paper is checked first. `run_cases.py` does the same as the Playground.
- A right set in the wrong order also goes to a person: the workflow reads by page. A slip after the third page does no harm.
- On the 9 trucks used for building (`gapdev`), the one complete truck was sent to a person because of a misread GSTIN.
- In the Playground itself the same 18 trucks gave the same 18 outcomes (`playground_gaps.csv`).

**The open weights decide the same.** The first 10 trucks of `final` with `bharatgenai/Patram1.5-7B` on our own GPU: 68 of 70 answers are the same to the letter as those of the hosted API, and all 10 decisions are the same
(`python track3/compare_open.py`).

### The version before it, in the Playground itself

**`workflow3.json` in the Playground, 42 new trucks (`five`), run once on 25 December 2026: 40 right (95.2%; 95% confidence 84% to 99%), none of the 26 problem trucks let go,
all 7 trucks for a person sent to a person, 2 of 16 clean trucks stopped** (`playground_five.csv`).

| `five`, 42 trucks | Right outcome | Problem trucks let go | Clean trucks stopped |
|---|---|---|---|
| Patram looks at the three papers and decides (API) | 38.1% (16) | 25 of 26 | 0 of 16 |
| One look at each paper + rules (API) | 83.3% (35) | **0 of 26** | 4 of 16 |
| Two looks (`workflow.json`, API) | 88.1% (37) | **0 of 26** | 4 of 16 |
| Three looks (`workflow3.json`, API) | 92.9% (39) | **0 of 26** | 2 of 16 |
| **Three looks in the Playground itself** | **95.2% (40)** | **0 of 26** | 2 of 16 |

The two trucks stopped in the Playground: `five_11` (two photos) was held and `five_12` (a blurred invoice) went to a person, both because a sign of the seller GSTIN was misread. The API run has the same two
and sends `five_31` to a person instead of holding it. With 26 problem trucks, 0 let go only shows that the true share is below about 11%.

**`workflow3.json` was itself the third version.** We tell the two before it, because they looked good first:

1. The first got 40 of 42 through the API on `three`, but in the Playground at least 4 of the 16 clean trucks were stopped (34 of the 42 trucks were run). For one, Patram wrote the vehicle number MH01AA0001 at two of three looks; it is
   not on the page. Our hints had described the form of a vehicle number, and two looks shared that hint. The third look no longer says anything about the form.
2. The second got 37 of 42 through the API on `four`, and 4 of the first 9 clean trucks were stopped in the Playground, so we ended that run. Signs were lost or swapped (ZZZF read as ZZF), or the letter O stood for a zero in a vehicle number.
   Now another paper of the same truck can settle such a doubt, and then the check digit or the full length must fit too.
   The price: if two looks read a really different value and the third happens to misread it as exactly the value on the other paper, a problem would pass. We have not seen this in 142 problem trucks.
3. Spelling the codes sign by sign inside the Extract blocks made it worse (116 instead of 43 wrong GSTINs in 722 and 744 readings) and was dropped (`results/tried_spelled`).

On the 186 trucks of the five sets it was built on, the final version has 178 right and lets none of the 116 problem trucks go; that is not a test result.
A look at three papers costs 9 Patram calls (45 credits). All our GSTINs start with ZZZ after the state code, so that they can belong to nobody; such a row of equal signs is harder to read than a real number.

### The version with two looks

`final`, 42 trucks, the same Patram for all three rows (API, `run_cases.py`):

| | Right outcome | Problem trucks let go | Clean trucks stopped |
|---|---|---|---|
| Patram looks at the three papers and decides | 38.1% (16) | 26 of 26 | 0 of 16 |
| One look at each paper + rules | 83.3% (35) | **0 of 26** | 4 of 16 |
| The workflow (two looks + rules) | **88.1%** (37) | **0 of 26** | 4 of 16 |

On the earlier `test` set: 38.1%, 90.5% and 92.9%; Patram alone let go 25 of 26, the workflow none. Patram reads 98.7% of the values
right at the first look, so the gain comes from the rules, not from better reading. The second look adds little: two more trucks right here, one more there.

### In the application: a third look at doubtful values, on 504 new trucks

Most clean trucks were stopped because a digit was lost at one look. `third.py` asks for such a value again, alone and spelled sign by sign. It is used in the application
([`suite`](../../suite/README.md)), not in the Playground: it asks for one value alone, which an Extract block for a whole page cannot do. It was built on the 144 trucks above, so it was tested on 504 new ones: the plan of `test`
twelve times with new values (seed 90417), frozen before any was read (`FROZEN_big.txt`), read once through the API on 24 December 2026.

| 504 trucks, 312 with a problem | Right outcome | Problem trucks let go | Clean trucks stopped |
|---|---|---|---|
| The workflow (two looks + rules) | 90.5% (456) | **0 of 312** | 42 of 192 (21.9%) |
| **With the third look** | **97.6%** (492) | **0 of 312** | **9 of 192** (4.7%) |

- With 0 of 312, the true share of problem trucks let go is below 1% (95% confidence) for papers like these. They are drawn and follow one plan of 42 cases; real papers can differ.
- The right outcome is 97.6% (95% confidence: 95.9% to 98.6%), so we do not claim 99%.
- 11 of the 12 wrong outcomes send a truck to a person: 8 clean ones, and 3 that should have been held. One clean truck (`big_011`, a phone photo and a photocopy) was held.
- It costs 1.33 more questions for each truck, besides the six.

`python track1/dispatch/big_test.py` scores the saved answers again, no key. The pictures are not in the repository; `--make <folder>` draws them again.

### The same 504 trucks with the reader of today, 27 December 2026

The gate now asks the 12 questions of `workflow6.json` and then each doubtful value alone (`any_layout.py`). It was built on other trucks, and no rule was changed after seeing these, but they are not new: the older reader had read them once.

| 504 trucks, 312 with a problem | Right outcome | Problem trucks let go | Clean trucks stopped |
|---|---|---|---|
| `workflow6.json` alone, as in the Playground | 96.6% (487) | **0 of 312** | 14 of 192 (7.3%) |
| **The gate of G2B** | **98.6%** (497) | **0 of 312** | **3 of 192** (1.6%) |

The seven misses: four trucks with a problem went to a person instead of being held, two clean ones went to a person, and one clean one (`big_087`) was held because Patram read a number with a digit too many. Since the repair of 28 December (below) that truck goes to a person; the counts are the same.
It costs 1.2 more questions for each truck. `python track1/dispatch/gate_test.py --set big` scores the saved answers again, no key.

### 96 trucks drawn to be hard, 28 December 2026

`big_087` was held because Patram read 448333680696 as 4483333680696. The repair: if one paper shows 12 digits and the other the same number with a digit more or fewer in a row, the papers do not contradict each other yet. The number is asked for twice more; two whole readings settle it, otherwise a person looks.
Papers checked before the drive may also have up to three more pages behind them. Patram says what each is; one more invoice, e-way bill or lorry receipt goes to a person.

Two sets of 48 (`make_runs.py`), each number with a digit three to five times in a row:

| Sent to the application G2B | Right outcome | Problem trucks let go | Clean trucks stopped |
|---|---|---|---|
| `runs`, seen: its first reading by the gate had 40 right and **1 of 20 let go**, a mistake of the repair, then corrected | 44 of 48 | 0 of 20 | 2 of 28 |
| **`runs2`, new values, read once after that** | **40 of 48** | **1 of 24** | **6 of 24** |

The truck let go (`runs2_41`) has 5352811118480 on a photo of its receipt, one 1 too many. Patram read 535281118480 every time, the number of the e-way bill, so nothing was left to compare. Of the clean ones stopped, three were held because both papers were misread in the same way,
one number stayed open, and two weighment slips were taken for a lorry receipt. The set is hard on purpose and says nothing about ordinary trucks. `python suite/playground_test.py --log` counts it again.

### Three e-way bills from the government's own manual

All papers above are drawn by us. The user manual of the e-way bill system (NIC, version 1.6) shows three filled bills, printed by the real system with test entries. We read them on 26 December 2026 with the four looks of `workflow4.json`.
A bill alone gives no GO or HOLD, so we count values: 26 that we could read on the pictures ourselves (four more are too blurred).

| | right | wrong | to a person |
|---|---|---|---|
| Patram, first look | 18 | 8 | |
| first run, the rules of the workflow | 16 | 3 | 7 |
| with [`realform.py`](realform.py), made after seeing these bills | 17 | 2 | 7 |

- The real form prints "KA12BE2345 & 3463 & 03/12/2022" in one box, and Patram copies the box. Our drawn bills do not do that. `realform.py` takes the vehicle number and the GSTIN out of such a box; it is used by the application, not by the Playground.
- The two that stay wrong: an invoice date that this bill does not print, and "hj73d" read as "h73d" in two of three looks.
- The GSTINs in the manual have a wrong check digit (they are test entries), so they go to a person even when they are read right.
- `realform.py` changes none of the 59,184 saved values of our own papers, so the results above still hold (`tests/test_third.py`).

```bash
python track1/dispatch/official_bills.py
```

### From the decision to the words

The workflow says GO, HOLD or PERSON. `explain.py` adds what the clerk needs next:

1. `repair.py` gives the values that both looks read the same to **Z3**, an engine for logical constraints. It looks for the cheapest set of changes to the papers
   that makes every rule hold: a new lorry receipt is cheaper than a new e-way bill, and that is cheaper than a new invoice. The costs are our own estimate.
2. **Patram writes the note** from the result. Code refuses a note with a number that is not in the result, with a value given to the wrong paper, or with a turned-around repair.

`python track1/dispatch/explain.py --set notes`, 42 new trucks (seed 7331), drawn after this step was frozen (`FROZEN_notes.txt`):

| | Patram alone, from the same values | Engine, then Patram |
|---|---|---|
| wrong value named (19 HOLD trucks) | 9 | **19** |
| notes with a false value | 10 of 42 | **0 of 42** |
| problem trucks told to go | 26 of 26 | **0 of 26** |

39 notes are Patram's own text, 3 are the plain sentences of the engine. On the same 42 trucks the frozen workflow decided 39 right (92.9%), let no problem
truck go and stopped 3 clean ones. The checker that accepts a note also counts the mistakes, so we read the 26 HOLD and PERSON notes ourselves: none is false; one (notes_29) names the new
e-way bill but not the new lorry receipt that goes with it. After this run we saw a wrong repair in a demo note that the checker had accepted and added a check for it; it changes none of the notes above.

**The order of the repairs is now fixed.** On 24 December 2026 we found that Z3 gives two equally cheap repairs in no fixed order, so the command above stopped in 4 of 6 tries: the question to
Patram had another order than the saved one. The repairs are now sorted (one line in `repair.py`; the repairs themselves are the same). For one truck, `notes_17`, Patram was asked again with the
sorted order; its new note is right and all totals in the table are the same. The command then gave the same result in 6 of 6 tries.

`workflow_note.json` is the same workflow with a Chat block for the note (`build_note.py`). The Playground has neither the repair engine nor the check of the text.
On 24 December 2026 we saw one note there, for `notes_24`: it named the right two values (70,269.44 on the invoice, 20,269.44 on the e-way bill) and kept the truck on hold. One note is an example, not a score.

### `workflow.json` in the Playground

All 42 trucks have run in the Playground (`playground_final.csv`; 33 on 23 December 2026, 9 on 24 December, because of its limit of 1,000 model calls in 24 hours).
**38 of 42 (90.5%) have the right outcome, none of the 26 problem trucks was let go, all 7 trucks for a person went to a person, and 3 of the 16 clean trucks were stopped.**

- `final_02` (clean) was held: the buyer GSTIN was misread. In the API run the same truck went to a person for another reason, a missing digit in the vehicle number.
- `final_14` (three phone photos) passed here; in the API run it was wrongly held. Patram does not always read a photo the same way.
- `final_03`, `final_07` and `final_18` went to a person, as in the API run.

**Corrected after this run.** The outcome was right, but the block for the dispatch clerk never opened, and the one for the supervisor only when a value was missing: their conditions asked for a
result that a Check block does not pass on. Two yes/no results (`sure`, `agree`) now open them. No rule that decides was changed: on all 144 saved trucks the
decision is the same as before, and every HOLD opens the clerk's block, every PERSON the supervisor's. In the Playground we checked one truck of each kind (`notes_24`, `notes_36`, `notes_03`).
The version of the runs above is `results/workflow_final.json` (checksum in `FROZEN_final_retry.txt`).

One truck takes six Patram calls, with `workflow3.json` nine. Give it at most 9 trucks at once (81 calls, about 50 seconds): with 45 at once it said "Patram 1.5 is busy" for 35 of them. The limit is 1,000 calls in 24 hours, so about 110 trucks.

### The five trucks with a wrong outcome

| Truck | Expected | Got | Why |
|---|---|---|---|
| `final_14`, three phone photos | GO | HOLD | the amount was misread the same way twice, so a clean truck was held |
| `final_02`, clean papers | GO | PERSON | one digit missing in the vehicle number at one look |
| `final_03`, last valid day | GO | PERSON | one digit missing in the e-way bill number |
| `final_07`, two phone photos | GO | PERSON | characters missing in both GSTINs |
| `final_18`, vehicle changed, photos | HOLD | PERSON | one digit missing, so it could not be called a contradiction |

One in four clean trucks is stopped. That is the price for letting none of the 26 through, and it is too much for a busy gate. Three looks bring it to one in eight, the third look of the application to about one in twenty; better photos help too.

## Repeat it

```bash
python track1/dispatch/run_cases.py --set final --from-cache        # score the saved answers again, no key
python track1/dispatch/run_cases.py --set final --base-url https://api-fnvaqy8u.bharatgen.com/v1 --model auto
python track1/dispatch/run_cases.py --set layouts2 --flow workflow6.json --from-cache # the 60 trucks of the newest test
python track1/dispatch/run_cases.py --set layouts --flow workflow5.json --from-cache # the 30 trucks in other layouts (or --set six, test, gaps, pack, hidden)
python track1/dispatch/baseline.py --set layouts six               # Patram alone, three ways
python paper/read_photos.py --set screen                           # the 18 phone photos of a screen
python track1/dispatch/run_cases.py --set six --flow workflow4.json --from-cache     # the version before it
python track1/dispatch/run_cases.py --set gaps --flow workflow4.json --from-cache    # missing papers (or --set pack)
python track1/dispatch/stages.py                                   # what each step adds
python track1/dispatch/timing.py                                   # how long the looks took
python track1/dispatch/run_cases.py --set five --flow workflow3.json --from-cache    # the same for three looks
python track1/dispatch/score_playground.py --set seven              # score the table copied from the Playground (or gaps, pack, pack --again, five, final)
python track1/dispatch/make_cases.py                                # draw all papers again (make_gaps.py: gapdev, gaps, pack)
```

`run_cases.py` runs the Extract blocks of the same workflow file through the API and the Check blocks with a small evaluator.

## What wrong papers have cost, from published sources

| What happened | Source |
|---|---|
| The e-way bill said 3552, the truck was 5332. Stopped on 23 May 2018 at 10.40 pm; invoice, lorry receipt and e-way bill otherwise matched. The penalty was cancelled on 2 January 2024, more than five years later | Allahabad High Court, [Hindustan Herbal Cosmetics, Writ Tax 1400 of 2019](https://www.livelaw.in/pdf_upload/hindustan-herbal-cosmetics-tax-515024.pdf) |
| The e-way bill said HR-46C-4623, the truck was HR-58C-4623: ₹59,00,000 demanded in January 2025. In March 2025 the court cancelled the order because the wrong paragraph had been used, and the office had to decide again | Allahabad High Court, [SL Yadav Cranes, Writ Tax 607 of 2025](https://indian-high-court-judgments.s3.ap-south-1.amazonaws.com/data/pdf/year=2025/court=9_13/bench=cisdb_16012018/UPHC010847452025_1_2025-03-07.pdf) |
| Wrong vehicle number in the e-way bill, goods and other papers matched, no satisfactory explanation: a penalty of ₹5,01,322 was upheld | GST Appellate Tribunal, Lucknow, [Umedica Laboratories](https://taxguru.in/goods-and-service-tax/incorrect-vehicle-number-bill-without-satisfactory-explanation-attracts-gst-penalty-gstat-lucknow.html) (report of December 2026) |
| A truck broke down and the new one was not entered in the e-way bill: ₹18,74,972 of tax and as much penalty were demanded in January 2020, and cancelled in June 2024 | Gujarat High Court, [Landmark Cars](https://www.nlftaxlex.com/post/minor-e-way-bill-error-due-to-truck-breakdown-doesn-t-warrant-eway-bill-vehicle-number-mismatch) (a commentary; we did not read the order) |
| In one petrochemical plant a truck needed 165 minutes on average instead of the planned 82. The security and vehicle check was the bottleneck; it was planned at 4 minutes and took longer. Nine documents were made for each truck | [Ravichandran, IIM Ahmedabad, 2003](https://www.iima.ac.in/sites/default/files/rnpfiles/2003-09-02nravichandran.pdf), with a survey of drivers |

The first two cases are a mistake this workflow looks for: a wrong vehicle number on the e-way bill. The application shows such rulings beside a truck that is held ([`suite`](../../suite/README.md#what-courts-and-offices-say-about-a-truck)); the decision does not depend on them.

**What we did not find:** how often papers are wrong, how many minutes a clerk needs to compare the papers of one truck today, and whether clerks would use such a tool.
These are published cases, not our own interviews; we have not interviewed dispatch clerks. The plant study is old and covers one plant. The rules are summarised for a demonstration; check them against the current law.
