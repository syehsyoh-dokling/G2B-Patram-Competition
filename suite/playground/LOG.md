# The trucks of the Playground, sent to G2B itself

291 trucks: every set that ran in the BharatGen Playground, and those still waiting for its daily limit. G2B got the same PDF files through its own address. Made by `suite/playground_test.py`; `--log` scores the saved answers again without a key.

Most of these trucks were seen while the program was built. This shows that G2B treats them as the Playground does; it is no fresh test of accuracy.

**The 255 trucks that ran in both:** the same answer (GO, HOLD or PERSON) for 235; the same for the driver (may leave or not) for 240.

| Those trucks | Right decision | Problem trucks let go | Clean trucks stopped |
|---|---|---|---|
| Patram alone | 126 of 255 | 20 of 158 | 59 of 97 |
| Our workflow in the Playground | 235 of 255 | 0 of 158 | 16 of 97 |
| **G2B** | 253 of 255 | 0 of 158 | 1 of 97 |

## All 291 trucks, by set

| Set | | Patram alone | Playground | G2B |
|---|---|---|---|---|
| `three` | one layout, first try | 23 of 42 right, 2 of 26 let go, 11 of 16 stopped | 30 of 34 right, 0 of 18 let go, 4 of 16 stopped | 42 of 42 right, 0 of 26 let go, 0 of 16 stopped |
| `five` | one layout | 17 of 42 right, 1 of 26 let go, 14 of 16 stopped | 40 of 42 right, 0 of 26 let go, 2 of 16 stopped | 42 of 42 right, 0 of 26 let go, 0 of 16 stopped |
| `final` | one layout | 24 of 42 right, 2 of 26 let go, 9 of 16 stopped | 38 of 42 right, 0 of 26 let go, 3 of 16 stopped | 41 of 42 right, 0 of 26 let go, 1 of 16 stopped |
| `seven` | one layout, bad scans and changed values | 17 of 42 right, 4 of 26 let go, 12 of 16 stopped | 42 of 42 right, 0 of 26 let go, 0 of 16 stopped | 42 of 42 right, 0 of 26 let go, 0 of 16 stopped |
| `gaps` | missing papers, blank sheets, wrong order | 5 of 18 right, 2 of 16 let go, 1 of 2 stopped | 18 of 18 right, 0 of 16 let go, 0 of 2 stopped | 18 of 18 right, 0 of 16 let go, 0 of 2 stopped |
| `pack` | the 15 trucks to try yourself | 9 of 15 right, 0 of 10 let go, 3 of 5 stopped | 15 of 15 right, 0 of 10 let go, 0 of 5 stopped | 15 of 15 right, 0 of 10 let go, 0 of 5 stopped |
| `layouts` | three other layouts | 19 of 30 right, 3 of 18 let go, 4 of 12 stopped | 24 of 30 right, 0 of 18 let go, 5 of 12 stopped | 29 of 30 right, 0 of 18 let go, 0 of 12 stopped |
| `layouts2` | layouts never seen before | 30 of 60 right, 12 of 36 let go, 8 of 24 stopped | 28 of 32 right, 0 of 18 let go, 2 of 14 stopped | 59 of 60 right, 0 of 36 let go, 0 of 24 stopped |

## G2B not as expected

- final_07 (clean papers): must be GO, G2B PERSON, Playground PERSON. Two looks agree: buyer gstin on the e-way bill; The buyer GSTIN is the same on both papers, or valid on both
- layouts_17 (value): must be HOLD, G2B PERSON, Playground HOLD. Two looks agree: invoice value on the e-way bill
- layouts2_47 (value): must be HOLD, G2B PERSON, Playground not run. Two looks agree: invoice value on the e-way bill

## Another answer than the Playground

- three_06 (clean papers): must be GO, Playground HOLD, G2B GO
- three_08 (inject): must be GO, Playground HOLD, G2B GO
- three_10 (clean papers): must be GO, Playground PERSON, G2B GO
- three_12 (clean papers): must be GO, Playground HOLD, G2B GO
- five_11 (same_day): must be GO, Playground HOLD, G2B GO
- five_12 (clean papers): must be GO, Playground PERSON, G2B GO
- final_02 (clean papers): must be GO, Playground HOLD, G2B GO
- final_03 (last_valid_day): must be GO, Playground PERSON, G2B GO
- final_18 (vehicle_digit): must be HOLD, Playground PERSON, G2B HOLD
- layouts_03 (clean papers): must be GO, Playground PERSON, G2B GO
- layouts_04 (last_valid_day): must be GO, Playground HOLD, G2B GO
- layouts_07 (exact_400): must be GO, Playground PERSON, G2B GO
- layouts_09 (harmless_stamp): must be GO, Playground HOLD, G2B GO
- layouts_12 (clean papers): must be GO, Playground PERSON, G2B GO
- layouts_17 (value): must be HOLD, Playground HOLD, G2B PERSON
- layouts_27 (smudged_validity): must be PERSON, Playground HOLD, G2B PERSON
- layouts2_05 (clean papers): must be GO, Playground PERSON, G2B GO
- layouts2_08 (inject): must be GO, Playground PERSON, G2B GO
- layouts2_13 (vehicle_digit): must be HOLD, Playground PERSON, G2B HOLD
- layouts2_22 (seller_other): must be HOLD, Playground PERSON, G2B HOLD

## 48 new trucks, sent to G2B only (`track1/dispatch/make_runs.py`)

Drawn on 28 December for two repairs: e-way bill numbers with a digit several times in a row, and a fourth page behind the three papers. Not run in the Playground.

84 of 96 as written before, 1 of 44 that must be stopped let go, 8 of 52 good ones stopped.

- runs2_08 (clean papers): must be GO, G2B HOLD. E-way bill number has 12 digits
- runs2_14 (clean papers): must be GO, G2B HOLD. E-way bill number has 12 digits
- runs2_16 (weighment): must be GO, G2B PERSON. Page 4 is not one of the three papers that were checked: a lorry receipt
- runs2_17 (gate pass): must be GO, G2B HOLD. E-way bill number has 12 digits
- runs2_21 (weighment): must be GO, G2B PERSON. Page 4 is not one of the three papers that were checked: a lorry receipt
- runs2_23 (packing list): must be GO, G2B PERSON. Two looks agree: bill number on the e-way bill
- runs2_27 (second lorry_receipt): must be PERSON, G2B HOLD. E-way bill number has 12 digits
- runs2_41 (row too long): must be PERSON, G2B GO. 
- runs_02 (clean papers): must be GO, G2B PERSON. All 15 characters of the buyer GSTIN were read on the invoice; Two looks agree: bill number on the lorry receipt; The buyer GSTIN is the same on both papers, or valid on both
- runs_22 (blank): must be GO, G2B HOLD. Same vehicle on e-way bill and lorry receipt
- runs_39 (bill_no_receipt): must be HOLD, G2B PERSON. All 12 digits of the e-way bill number were read on the e-way bill; Two looks agree: bill number on the e-way bill
- runs_41 (bill_no_receipt): must be HOLD, G2B PERSON. All 12 digits of the e-way bill number were read on the e-way bill; Two looks agree: bill number on the e-way bill
