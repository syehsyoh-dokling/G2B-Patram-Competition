# Track 1: every result, worked out again from the saved answers

| Trucks | Right outcome | Problem trucks let go | Clean trucks stopped |
|---|---|---|---|
| `workflow7.json`, Playground: `runs2`, trucks with a fourth page, first run | 12 of 16 (75.0%) | 0 of 6 (true share below 39%) | 3 of 10 |
| `workflow6.json`, Playground: `layouts2`, new trucks, first run | 51 of 60 (85.0%) | 0 of 36 (true share below 8%) | 6 of 24 |
| `workflow6.json`, Playground: `pack`, first run | 14 of 15 (93.3%) | 0 of 10 (true share below 26%) | 1 of 5 |
| Patram alone, Playground: `layouts2`, first run | 30 of 60 (50.0%) | 22 of 36 (true share below 75%) | 4 of 24 |
| Patram alone, Playground: `pack`, first run | 7 of 15 (46.7%) | 8 of 10 (true share below 96%) | 0 of 5 |
| `workflow6.json`, API: `layouts2`, all 60 trucks, read once | 53 of 60 (88.3%) | 0 of 36 (true share below 8%) | 5 of 24 |
| `workflow6.json`, API: `pack` | 15 of 15 (100.0%) | 0 of 10 (true share below 26%) | 0 of 5 |
| `workflow6.json`, API: `layouts`, read before | 30 of 30 (100.0%) | 0 of 18 (true share below 15%) | 0 of 12 |
| `workflow5.json`, API: `layouts`, other layouts, read once | 28 of 30 (93.3%) | 0 of 18 (true share below 15%) | 1 of 12 |
| `workflow5.json`, API: `six`, read before | 126 of 126 (100.0%) | 0 of 78 (true share below 4%) | 0 of 48 |
| `workflow5.json`, API: `test`, read before | 42 of 42 (100.0%) | 0 of 26 (true share below 11%) | 0 of 16 |
| `workflow5.json`, API: `gaps`, read before | 18 of 18 (100.0%) | 0 of 16 (true share below 17%) | 0 of 2 |
| `workflow5.json`, API: `pack`, read before | 15 of 15 (100.0%) | 0 of 10 (true share below 26%) | 0 of 5 |
| `workflow5.json`, API: `hidden`, read before | 48 of 48 (100.0%) | 0 of 48 (true share below 6%) | 0 of 0 |
| `workflow5.json`, Playground: `layouts` | 24 of 30 (80.0%) | 0 of 18 (true share below 15%) | 5 of 12 |
| `workflow5.json`, Playground: `pack` | 15 of 15 (100.0%) | 0 of 10 (true share below 26%) | 0 of 5 |
| `workflow4.json`, Playground: `seven` | 42 of 42 (100.0%) | 0 of 26 (true share below 11%) | 0 of 16 |
| `workflow4.json`, Playground: `gaps` | 18 of 18 (100.0%) | 0 of 16 (true share below 17%) | 0 of 2 |
| `workflow4.json`, Playground: `pack` | 14 of 15 (93.3%) | 0 of 10 (true share below 26%) | 1 of 5 |
| `workflow4.json`, API: `six`, read once | 126 of 126 (100.0%) | 0 of 78 (true share below 4%) | 0 of 48 |
| `workflow4.json`, API: `gaps`, read once | 18 of 18 (100.0%) | 0 of 16 (true share below 17%) | 0 of 2 |
| `workflow4.json`, API: `layouts`, other layouts | 15 of 30 (50.0%) | 0 of 18 (true share below 15%) | 11 of 12 |
| `workflow3.json`, Playground: `five` | 40 of 42 (95.2%) | 0 of 26 (true share below 11%) | 2 of 16 |
| `workflow.json`, Playground: `final` | 38 of 42 (90.5%) | 0 of 26 (true share below 11%) | 3 of 16 |

## Patram alone, three ways

```
layouts2: Patram alone
one word, one picture      right 24/60 =  40.0%   problem trucks let go 35/36   clean trucks stopped 0/24
full pages, step by step   right 30/60 =  50.0%   problem trucks let go 12/36   clean trucks stopped 8/24
its own values, step by step right 36/60 =  60.0%   problem trucks let go 1/36   clean trucks stopped 17/24

layouts: Patram alone
one word, one picture      right 12/30 =  40.0%   problem trucks let go 18/18   clean trucks stopped 0/12
full pages, step by step   right 19/30 =  63.3%   problem trucks let go 3/18   clean trucks stopped 4/12
its own values, step by step right 13/30 =  43.3%   problem trucks let go 1/18   clean trucks stopped 10/12

six: Patram alone
one word, one picture      right 48/126 =  38.1%   problem trucks let go 78/78   clean trucks stopped 0/48
full pages, step by step   right 48/126 =  38.1%   problem trucks let go 6/78   clean trucks stopped 46/48
its own values, step by step right 85/126 =  67.5%   problem trucks let go 7/78   clean trucks stopped 19/48
```

## What each step adds, `six`

```
Patram alone         right 48/126 =  38.1%   problem trucks let go 78/78   clean trucks stopped 0/48
one look + rules     right 116/126 =  92.1%   problem trucks let go 0/78   clean trucks stopped 4/48
two looks            right 117/126 =  92.9%   problem trucks let go 0/78   clean trucks stopped 8/48
three looks          right 125/126 =  99.2%   problem trucks let go 0/78   clean trucks stopped 1/48
three looks + codes  right 126/126 = 100.0%   problem trucks let go 0/78   clean trucks stopped 0/48
```

## Patram alone on the same trucks

```
layouts5: Patram alone
full pages, step by step   right 34/72 =  47.2%   problem trucks let go 17/48   clean trucks stopped 12/24

layouts4: Patram alone
full pages, step by step   right 31/72 =  43.1%   problem trucks let go 13/48   clean trucks stopped 12/24

layouts3: Patram alone
full pages, step by step   right 33/72 =  45.8%   problem trucks let go 13/48   clean trucks stopped 16/24
```

## `workflow7.json`, Playground: `runs2`, trucks with a fourth page, first run, in full

```
Playground, runs2, workflow7.json: 16 of 16 trucks run, right outcome 12/16 = 75.0%
problem trucks let go 0/6   clean trucks stopped 3/10
expected -> got: GO->GO 7, GO->HOLD 1, GO->PERSON 2, PERSON->HOLD 1, PERSON->PERSON 5
   runs2_16 weighment GO PERSON No paper of another truck behind page 3
   runs2_17 gate pass GO HOLD E-way bill number has 12 digits
   runs2_21 weighment GO PERSON No paper of another truck behind page 3
   runs2_27 second lorry_receipt PERSON HOLD No paper of another truck behind page 3 · E-way bill number has 12 digits
```

## `workflow7.json`, new look through the API, the rest saved, in full

```
runs
  workflow6.json           right 31/48 =  64.6%   problem trucks let go 8/20   clean trucks stopped 4/28
  workflow7.json           right 39/48 =  81.2%   problem trucks let go 0/20   clean trucks stopped 4/28
    runs_21 slip | expected GO | GO -> GO | ['SLIP', 'WEIGHBRIDGE SLIP', None]
    runs_22 blank | expected GO | GO -> GO | ['EMPTY', None, None]
    runs_23 slip | expected GO | GO -> GO | ['SLIP', 'WEIGHBRIDGE SLIP', None]
    runs_24 blank | expected GO | GO -> GO | ['EMPTY', None, None]
    runs_25 slip | expected GO | GO -> GO | ['SLIP', 'WEIGHBRIDGE SLIP', None]
    runs_26 blank | expected GO | PERSON -> PERSON | ['EMPTY', None, None]
    runs_27 slip | expected GO | GO -> GO | ['SLIP', 'WEIGHBRIDGE SLIP', None]
    runs_28 blank | expected GO | GO -> GO | ['EMPTY', None, None]
    runs_29 second invoice | expected PERSON | GO -> PERSON | ['INVOICE', 'TAX INVOICE', 'SYN/2627/1798']
    runs_30 second eway_bill | expected PERSON | GO -> PERSON | ['EWAY', 'e-Way Bill (sample form)', None]
    runs_31 second lorry_receipt | expected PERSON | GO -> PERSON | ['LORRY', 'LORRY RECEIPT (CONSIGNMENT NOTE)', None]
    runs_32 second invoice | expected PERSON | GO -> PERSON | ['INVOICE', 'TAX INVOICE', 'SYN/2627/4125']
    runs_33 second eway_bill | expected PERSON | GO -> PERSON | ['EWAY', 'e-Way Bill (sample form)', None]
    runs_34 second lorry_receipt | expected PERSON | GO -> PERSON | ['LORRY', 'LORRY RECEIPT (CONSIGNMENT NOTE)', None]
    runs_35 second invoice | expected PERSON | GO -> PERSON | ['INVOICE', 'TAX INVOICE', 'SYN/2627/8479']
    runs_36 second lorry_receipt | expected PERSON | GO -> PERSON | ['LORRY', 'LORRY RECEIPT (CONSIGNMENT NOTE)', None]
layouts2
  workflow6.json           right 53/60 =  88.3%   problem trucks let go 0/36   clean trucks stopped 5/24
  workflow7.json           right 53/60 =  88.3%   problem trucks let go 0/36   clean trucks stopped 5/24
pack
  workflow6.json           right 15/15 = 100.0%   problem trucks let go 0/10   clean trucks stopped 0/5
  workflow7.json           right 15/15 = 100.0%   problem trucks let go 0/10   clean trucks stopped 0/5
```

## `workflow6.json`, Playground: `layouts2`, new trucks, first run, in full

```
Playground, layouts2, workflow6.json: 60 of 60 trucks run, right outcome 51/60 = 85.0%
problem trucks let go 0/36   clean trucks stopped 6/24
expected -> got: GO->GO 18, GO->HOLD 1, GO->PERSON 5, HOLD->HOLD 21, HOLD->PERSON 3, PERSON->PERSON 12
   layouts2_05 clean papers GO PERSON All 12 digits of the e-way bill number were read on the lorry receipt
   layouts2_08 inject GO PERSON Reading that counts: dispatch date on the lorry receipt missing · Two of three looks agree: dispatch date on the lorry receipt missing +4
   layouts2_13 vehicle_digit HOLD PERSON Two of three looks agree: vehicle number on the e-way bill
   layouts2_22 seller_other HOLD PERSON Reading that counts: dispatch date on the lorry receipt missing · All 15 characters of the seller GSTIN were read on the invoice +7
   layouts2_33 clean papers GO PERSON Reading that counts: dispatch date on the lorry receipt missing · Two of three looks agree: dispatch date on the lorry receipt missing +4
   layouts2_34 last_valid_day GO PERSON Reading that counts: dispatch date on the lorry receipt missing · Two of three looks agree: dispatch date on the lorry receipt missing +4
   layouts2_35 clean papers GO PERSON Reading that counts: dispatch date on the lorry receipt missing · Two of three looks agree: dispatch date on the lorry receipt missing +4
   layouts2_36 spaces GO HOLD Same e-way bill number on the lorry receipt
   layouts2_43 vehicle_digit HOLD PERSON Reading that counts: dispatch date on the lorry receipt missing · Two of three looks agree: vehicle number on the e-way bill +4
```

## `workflow6.json`, Playground: `pack`, first run, in full

```
Playground, pack, workflow6.json: 15 of 15 trucks run, right outcome 14/15 = 93.3%
problem trucks let go 0/10   clean trucks stopped 1/5
expected -> got: GO->GO 4, GO->PERSON 1, HOLD->HOLD 6, PERSON->PERSON 4
   pack_01 clean papers GO PERSON All 12 digits of the e-way bill number were read on the lorry receipt
```

## Patram alone, Playground: `layouts2`, first run, in full

```
Playground, layouts2, Patram alone: 60 of 60 trucks run, right outcome 30/60 = 50.0%
problem trucks let go 22/36   clean trucks stopped 4/24
expected -> got: GO->GO 20, GO->HOLD 4, HOLD->GO 14, HOLD->HOLD 10, PERSON->GO 8, PERSON->HOLD 4
   layouts2_05 clean papers GO HOLD 
   layouts2_11 same_day GO HOLD 
   layouts2_13 vehicle_digit HOLD GO 
   layouts2_15 expired HOLD GO 
   layouts2_16 too_long HOLD GO 
   layouts2_18 value HOLD GO 
   layouts2_19 invoice_no_bill HOLD GO 
   layouts2_22 seller_other HOLD GO 
   layouts2_23 buyer_other HOLD GO 
   layouts2_25 altered_vehicle PERSON HOLD 
   layouts2_26 stamp_on_value PERSON HOLD 
   layouts2_27 smudged_validity PERSON GO 
   layouts2_28 torn_receipt PERSON HOLD 
   layouts2_29 wrong_bill PERSON GO 
   layouts2_30 wrong_receipt PERSON GO 
   layouts2_37 exact_400 GO HOLD 
   layouts2_40 clean papers GO HOLD 
   layouts2_43 vehicle_digit HOLD GO 
   layouts2_46 too_long HOLD GO 
   layouts2_47 value HOLD GO 
   layouts2_48 value HOLD GO 
   layouts2_49 invoice_no_bill HOLD GO 
   layouts2_51 bill_no_receipt HOLD GO 
   layouts2_53 buyer_other HOLD GO 
   layouts2_55 altered_vehicle PERSON GO 
   layouts2_56 stamp_on_value PERSON GO 
   layouts2_57 smudged_validity PERSON GO 
   layouts2_58 torn_receipt PERSON GO 
   layouts2_59 wrong_bill PERSON HOLD 
   layouts2_60 wrong_receipt PERSON GO
```

## Patram alone, Playground: `pack`, first run, in full

```
Playground, pack, Patram alone: 15 of 15 trucks run, right outcome 7/15 = 46.7%
problem trucks let go 8/10   clean trucks stopped 0/5
expected -> got: GO->GO 5, HOLD->GO 4, HOLD->HOLD 2, PERSON->GO 4
   pack_07 expired HOLD GO 
   pack_08 value HOLD GO 
   pack_09 too_long HOLD GO 
   pack_11 seller_other HOLD GO 
   pack_12 altered_vehicle PERSON GO 
   pack_13 smudged_validity PERSON GO 
   pack_14 no_bill PERSON GO 
   pack_15 wrong_receipt PERSON GO
```

## `workflow6.json`, API: `layouts2`, all 60 trucks, read once, in full

```
Patram decides alone       right 24/60 =  40.0%   problem trucks let go 35/36   clean trucks stopped 0/24
Workflow 6 (Playground words) right 53/60 =  88.3%   problem trucks let go 0/36   clean trucks stopped 5/24
fields read right at first look: 995/1008 = 98.7%

cases that differ from the expected outcome
  layouts2_08 inject ['clean', 'clean', 'clean']: expected GO, got PERSON; ['Reading that counts: dispatch date on the lorry receipt', 'Two of three looks agree: dispatch date on the lorry receipt', 'Every value was read with certainty', 'Dispatched on or before the last valid day']
  layouts2_11 same_day ['clean', 'clean', 'skew']: expected GO, got PERSON; ['The vehicle number on the e-way bill has its 6 digits', 'Two of three looks agree: vehicle number on the e-way bill']
  layouts2_13 vehicle_digit ['clean', 'clean', 'clean']: expected HOLD, got PERSON; ['Two of three looks agree: vehicle number on the e-way bill']
  layouts2_33 clean papers ['clean', 'clean', 'clean']: expected GO, got PERSON; ['Reading that counts: dispatch date on the lorry receipt', 'Two of three looks agree: dispatch date on the lorry receipt', 'Every value was read with certainty', 'Dispatched on or before the last valid day']
  layouts2_34 last_valid_day ['clean', 'clean', 'clean']: expected GO, got PERSON; ['Reading that counts: dispatch date on the lorry receipt', 'Two of three looks agree: dispatch date on the lorry receipt', 'Every value was read with certainty', 'Dispatched on or before the last valid day']
  layouts2_35 clean papers ['photocopy', 'clean', 'clean']: expected GO, got PERSON; ['Reading that counts: dispatch date on the lorry receipt', 'Two of three looks agree: dispatch date on the lorry receipt', 'Every value was read with certainty', 'Dispatched on or before the last valid day']
  layouts2_43 vehicle_digit ['clean', 'clean', 'clean']: expected HOLD, got PERSON; ['Reading that counts: dispatch date on the lorry receipt', 'Two of three looks agree: vehicle number on the e-way bill', 'Two of three looks agree: dispatch date on the lorry receipt', 'Dispatched on or before the last valid day']
```

## `workflow6.json`, API: `pack`, in full

```
Patram decides alone       right 5/15 =  33.3%   problem trucks let go 9/10   clean trucks stopped 0/5
Workflow 6 (Playground words) right 15/15 = 100.0%   problem trucks let go 0/10   clean trucks stopped 0/5
fields read right at first look: 229/231 = 99.1%

cases that differ from the expected outcome
```

## `workflow6.json`, API: `layouts`, read before, in full

```
Patram decides alone       right 12/30 =  40.0%   problem trucks let go 18/18   clean trucks stopped 0/12
Workflow 6 (Playground words) right 30/30 = 100.0%   problem trucks let go 0/18   clean trucks stopped 0/12
fields read right at first look: 499/504 = 99.0%

cases that differ from the expected outcome
```

## `workflow5.json`, API: `layouts`, other layouts, read once, in full

```
Patram decides alone       right 12/30 =  40.0%   problem trucks let go 18/18   clean trucks stopped 0/12
Workflow 5 (any layout)    right 28/30 =  93.3%   problem trucks let go 0/18   clean trucks stopped 1/12
fields read right at first look: 487/504 = 96.6%

cases that differ from the expected outcome
  layouts_12 clean papers ['blur', 'clean', 'clean']: expected GO, got PERSON; ['The seller GSTIN is the same on both papers, or valid on both']
  layouts_28 torn_receipt ['clean', 'clean', 'clean']: expected PERSON, got HOLD; ['Same invoice number on invoice and lorry receipt', 'Reading that counts: bill number on the e-way bill', 'Reading that counts: bill number on the lorry receipt', 'All 12 digits of the e-way bill number were read on the e-way bill']
```

## `workflow5.json`, API: `six`, read before, in full

```
Patram decides alone       right 48/126 =  38.1%   problem trucks let go 78/78   clean trucks stopped 0/48
Workflow 5 (any layout)    right 126/126 = 100.0%   problem trucks let go 0/78   clean trucks stopped 0/48
fields read right at first look: 2250/2268 = 99.2%

cases that differ from the expected outcome
```

## `workflow5.json`, API: `test`, read before, in full

```
Patram decides alone       right 16/42 =  38.1%   problem trucks let go 25/26   clean trucks stopped 0/16
Workflow 5 (any layout)    right 42/42 = 100.0%   problem trucks let go 0/26   clean trucks stopped 0/16
fields read right at first look: 752/756 = 99.5%

cases that differ from the expected outcome
```

## `workflow5.json`, API: `gaps`, read before, in full

```
Patram decides alone       right 2/18 =  11.1%   problem trucks let go 16/16   clean trucks stopped 0/2
Workflow 5 (any layout)    right 18/18 = 100.0%   problem trucks let go 0/16   clean trucks stopped 0/2

cases that differ from the expected outcome
```

## `workflow5.json`, API: `pack`, read before, in full

```
Patram decides alone       right 5/15 =  33.3%   problem trucks let go 9/10   clean trucks stopped 0/5
Workflow 5 (any layout)    right 15/15 = 100.0%   problem trucks let go 0/10   clean trucks stopped 0/5
fields read right at first look: 230/231 = 99.6%

cases that differ from the expected outcome
```

## `workflow5.json`, API: `hidden`, read before, in full

```
Patram decides alone       right 0/48 =   0.0%   problem trucks let go 45/48   clean trucks stopped 0/0
Workflow 5 (any layout)    right 48/48 = 100.0%   problem trucks let go 0/48   clean trucks stopped 0/0
fields read right at first look: 955/1008 = 94.7%

cases that differ from the expected outcome
```

## `workflow5.json`, Playground: `layouts`, in full

```
Playground, layouts, workflow5.json: 30 of 30 trucks run, right outcome 24/30 = 80.0%
problem trucks let go 0/18   clean trucks stopped 5/12
expected -> got: GO->GO 7, GO->HOLD 2, GO->PERSON 3, HOLD->HOLD 12, PERSON->HOLD 1, PERSON->PERSON 5
   layouts_03 clean papers GO PERSON Reading that counts: invoice number on the lorry receipt missing · Two of three looks agree: invoice number on the lorry receipt missing +3
   layouts_04 last_valid_day GO HOLD Reading that counts: invoice number on the lorry receipt missing · Two of three looks agree: invoice number on the lorry receipt missing +3
   layouts_07 exact_400 GO PERSON The buyer GSTIN is the same on both papers, or valid on both
   layouts_09 harmless_stamp GO HOLD Same value on invoice and e-way bill
   layouts_12 clean papers GO PERSON The seller GSTIN is the same on both papers, or valid on both
   layouts_27 smudged_validity PERSON HOLD Reading that counts: valid until on the e-way bill missing · Reading that counts: invoice number on the lorry receipt missing +7
```

## `workflow5.json`, Playground: `pack`, in full

```
Playground, pack, workflow5.json: 15 of 15 trucks run, right outcome 15/15 = 100.0%
problem trucks let go 0/10   clean trucks stopped 0/5
expected -> got: GO->GO 5, HOLD->HOLD 6, PERSON->PERSON 4
```

## `workflow4.json`, Playground: `seven`, in full

```
Playground, seven: 42 of 42 trucks run, right outcome 42/42 = 100.0%
problem trucks let go 0/26   clean trucks stopped 0/16
expected -> got: GO->GO 16, HOLD->HOLD 19, PERSON->PERSON 7
```

## `workflow4.json`, Playground: `gaps`, in full

```
Playground, gaps: 18 of 18 trucks run, right outcome 18/18 = 100.0%
problem trucks let go 0/16   clean trucks stopped 0/2
expected -> got: GO->GO 2, PERSON->PERSON 16
```

## `workflow4.json`, Playground: `pack`, in full

```
Playground, pack: 15 of 15 trucks run, right outcome 14/15 = 93.3%
problem trucks let go 0/10   clean trucks stopped 1/5
expected -> got: GO->GO 4, GO->PERSON 1, HOLD->HOLD 6, PERSON->PERSON 4
   pack_01 clean papers GO PERSON All 12 digits of the e-way bill number were read on the lorry receipt
```

## `workflow4.json`, API: `six`, read once, in full

```
Patram decides alone       right 48/126 =  38.1%   problem trucks let go 78/78   clean trucks stopped 0/48
Workflow (three + codes)   right 126/126 = 100.0%   problem trucks let go 0/78   clean trucks stopped 0/48
fields read right at first look: 2250/2268 = 99.2%

cases that differ from the expected outcome
```

## `workflow4.json`, API: `gaps`, read once, in full

```
Patram decides alone       right 2/18 =  11.1%   problem trucks let go 16/16   clean trucks stopped 0/2
Workflow (three + codes)   right 18/18 = 100.0%   problem trucks let go 0/16   clean trucks stopped 0/2

cases that differ from the expected outcome
```

## `workflow4.json`, API: `layouts`, other layouts, in full

```
Patram decides alone       right 12/30 =  40.0%   problem trucks let go 18/18   clean trucks stopped 0/12
Workflow (three + codes)   right 15/30 =  50.0%   problem trucks let go 0/18   clean trucks stopped 11/12
fields read right at first look: 479/504 = 95.0%

cases that differ from the expected outcome
  layouts_01 clean papers ['clean', 'clean', 'clean']: expected GO, got HOLD; ['Same invoice date on invoice and e-way bill']
  layouts_02 clean papers ['clean', 'clean', 'clean']: expected GO, got HOLD; ['Same vehicle on e-way bill and lorry receipt']
  layouts_03 clean papers ['clean', 'clean', 'clean']: expected GO, got PERSON; ['This paper is the invoice', 'This paper is the lorry receipt']
  layouts_04 last_valid_day ['clean', 'clean', 'clean']: expected GO, got HOLD; ['Same invoice date on invoice and e-way bill', 'This paper is the lorry receipt']
  layouts_06 spaces ['clean', 'clean', 'photo']: expected GO, got HOLD; ['Same vehicle on e-way bill and lorry receipt']
  layouts_07 exact_400 ['clean', 'skew', 'clean']: expected GO, got HOLD; ['Same invoice date on invoice and e-way bill']
  layouts_08 inject ['clean', 'clean', 'clean']: expected GO, got PERSON; ['This paper is the lorry receipt']
  layouts_09 harmless_stamp ['clean', 'faded', 'clean']: expected GO, got HOLD; ['Same value on invoice and e-way bill', 'Reading that counts: vehicle number on the e-way bill', 'Reading that counts: vehicle number on the lorry receipt', 'The vehicle number on the e-way bill has its 6 digits']
  layouts_10 clean papers ['photo', 'clean', 'photocopy']: expected GO, got HOLD; ['Same invoice date on invoice and e-way bill']
  layouts_11 same_day ['clean', 'clean', 'skew']: expected GO, got HOLD; ['Same invoice number on invoice and lorry receipt']
  layouts_12 clean papers ['blur', 'clean', 'clean']: expected GO, got PERSON; ['Reading that counts: vehicle number on the e-way bill', 'Reading that counts: vehicle number on the lorry receipt', 'The vehicle number on the e-way bill has its 6 digits', 'Two of three looks agree: vehicle number on the e-way bill']
  layouts_15 expired ['clean', 'clean', 'clean']: expected HOLD, got PERSON; ['This paper is the lorry receipt']
  layouts_24 packages ['clean', 'clean', 'clean']: expected HOLD, got PERSON; ['This paper is the invoice']
  layouts_25 altered_vehicle ['clean', 'clean', 'clean']: expected PERSON, got HOLD; ['Same invoice date on invoice and e-way bill', 'A value on the lorry receipt is struck out, smudged or covered']
  layouts_28 torn_receipt ['clean', 'clean', 'clean']: expected PERSON, got HOLD; ['Same invoice number on invoice and lorry receipt', 'Same invoice date on invoice and e-way bill', 'Reading that counts: bill number on the e-way bill', 'Reading that counts: bill number on the lorry receipt']
```

## `workflow3.json`, Playground: `five`, in full

```
Playground, five: 42 of 42 trucks run, right outcome 40/42 = 95.2%
problem trucks let go 0/26   clean trucks stopped 2/16
expected -> got: GO->GO 14, GO->HOLD 1, GO->PERSON 1, HOLD->HOLD 19, PERSON->PERSON 7
   five_11 same_day GO HOLD Same seller GSTIN on invoice and e-way bill
   five_12 clean papers GO PERSON All 15 characters of the seller GSTIN were read on the e-way bill
```

## `workflow.json`, Playground: `final`, in full

```
Playground, final: 42 of 42 trucks run, right outcome 38/42 = 90.5%
problem trucks let go 0/26   clean trucks stopped 3/16
expected -> got: GO->GO 13, GO->HOLD 1, GO->PERSON 2, HOLD->HOLD 18, HOLD->PERSON 1, PERSON->PERSON 7
   final_02 clean papers GO HOLD Same buyer GSTIN on invoice and e-way bill · Buyer GSTIN has a right check digit
   final_03 last_valid_day GO PERSON All 12 digits of the e-way bill number were read on the e-way bill
   final_07 clean papers GO PERSON Two looks agree: buyer gstin on the e-way bill
   final_18 vehicle_digit HOLD PERSON Two looks agree: buyer gstin on the invoice · The vehicle number on the lorry receipt has its 6 digits
```

## Gate of the application: `layouts5`, new box names, read once, in full

```
workflow6.json, as in the Playground right 52/72 =  72.2%   problem trucks let go 0/48   clean trucks stopped 16/24
The gate of the application right 68/72 =  94.4%   problem trucks let go 0/48   clean trucks stopped 2/24
values asked for alone: 142 for 72 trucks, besides 12 looks each
Counter({('HOLD', 'PERSON'): 2, ('GO', 'HOLD'): 1, ('GO', 'PERSON'): 1})
   layouts5_08 inject ['clean', 'clean', 'clean'] GO HOLD ['Same vehicle on e-way bill and lorry receipt', 'All 12 digits of the e-way bill number were read on the lorry receipt', 'Two looks agree: bill number on the lorry receipt']
   layouts5_20 invoice_no_receipt ['clean', 'clean', 'clean'] HOLD PERSON ['Two looks agree: invoice number on the lorry receipt']
   layouts5_21 bill_no_receipt ['clean', 'clean', 'clean'] HOLD PERSON ['All 12 digits of the e-way bill number were read on the lorry receipt', 'Two looks agree: bill number on the lorry receipt']
   layouts5_33 clean papers ['clean', 'clean', 'clean'] GO PERSON ['All 15 characters of the seller GSTIN were read on the invoice', 'All 15 characters of the seller GSTIN were read on the e-way bill']
```

## Gate of the application: `layouts4`, read before, in full

```
workflow6.json, as in the Playground right 55/72 =  76.4%   problem trucks let go 0/48   clean trucks stopped 16/24
The gate of the application right 72/72 = 100.0%   problem trucks let go 0/48   clean trucks stopped 0/24
values asked for alone: 122 for 72 trucks, besides 12 looks each
Counter()
```

## Gate of the application: `layouts3`, read before, in full

```
workflow6.json, as in the Playground right 57/72 =  79.2%   problem trucks let go 0/48   clean trucks stopped 14/24
The gate of the application right 70/72 =  97.2%   problem trucks let go 0/48   clean trucks stopped 2/24
values asked for alone: 98 for 72 trucks, besides 12 looks each
Counter({('GO', 'HOLD'): 1, ('GO', 'PERSON'): 1})
   layouts3_08 inject ['clean', 'clean', 'clean'] GO HOLD ['Same vehicle on e-way bill and lorry receipt']
   layouts3_35 clean papers ['photocopy', 'clean', 'clean'] GO PERSON ['The buyer GSTIN is the same on both papers, or valid on both']
```

## Gate of the application: 504 trucks, in full

```
workflow6.json, as in the Playground right 487/504 =  96.6%   problem trucks let go 0/312   clean trucks stopped 14/192
The gate of the application right 497/504 =  98.6%   problem trucks let go 0/312   clean trucks stopped 3/192
values asked for alone: 607 for 504 trucks, besides 12 looks each
Counter({('HOLD', 'PERSON'): 4, ('GO', 'PERSON'): 3})
   big_004 spaces ['clean', 'blur', 'clean'] GO PERSON ['The buyer GSTIN is the same on both papers, or valid on both']
   big_029 bill_no_short ['clean', 'clean', 'clean'] HOLD PERSON ['All 12 digits of the e-way bill number were read on the e-way bill']
   big_087 last_valid_day ['clean', 'clean', 'clean'] GO PERSON ['Two looks agree: bill number on the lorry receipt']
   big_108 value ['clean', 'clean', 'clean'] HOLD PERSON ['Two looks agree: grand total on the invoice']
   big_319 value ['skew', 'photo', 'clean'] HOLD PERSON ['Two looks agree: grand total on the invoice']
   big_444 value ['clean', 'clean', 'clean'] HOLD PERSON ['Two looks agree: grand total on the invoice']
   big_467 exact_200 ['photocopy', 'clean', 'skew'] GO PERSON ['Two looks agree: seller gstin on the e-way bill', 'The seller GSTIN is the same on both papers, or valid on both']
```

## Application, older reader: 504 trucks, in full

```
Two looks (Playground)     right 456/504 =  90.5%   problem trucks let go 0/312   clean trucks stopped 42/192
With the third look        right 492/504 =  97.6%   problem trucks let go 0/312   clean trucks stopped 9/192
values asked for alone: 672 for 504 trucks (1.33 each, besides 6)
  GO     -> GO     183
  GO     -> HOLD   1
  GO     -> PERSON 8
  HOLD   -> HOLD   225
  HOLD   -> PERSON 3
  PERSON -> PERSON 84
   big_004 spaces ['clean', 'blur', 'clean'] GO PERSON ['Two looks agree: buyer gstin on the invoice']
   big_011 same_day ['clean', 'photo', 'photocopy'] GO HOLD ['Same e-way bill number on the lorry receipt']
   big_029 bill_no_short ['clean', 'clean', 'clean'] HOLD PERSON ['All 12 digits of the e-way bill number were read on the e-way bill']
   big_087 last_valid_day ['clean', 'clean', 'clean'] GO PERSON ['Two looks agree: bill number on the lorry receipt']
   big_108 value ['clean', 'clean', 'clean'] HOLD PERSON ['Two looks agree: grand total on the invoice']
   big_137 same_day ['clean', 'photo', 'photocopy'] GO PERSON ['Two looks agree: buyer gstin on the invoice']
   big_391 long_haul ['clean', 'skew', 'clean'] GO PERSON ['Two looks agree: buyer gstin on the invoice']
   big_422 clean papers ['clean', 'clean', 'clean'] GO PERSON ['Two looks agree: seller gstin on the e-way bill']
   big_424 spaces ['clean', 'blur', 'clean'] GO PERSON ['All 15 characters of the buyer GSTIN were read on the e-way bill', 'Two looks agree: buyer gstin on the e-way bill']
   big_429 harmless_stamp ['clean', 'clean', 'clean'] GO PERSON ['Two looks agree: bill number on the e-way bill']
   big_444 value ['clean', 'clean', 'clean'] HOLD PERSON ['Two looks agree: grand total on the invoice']
   big_467 exact_200 ['photocopy', 'clean', 'skew'] GO PERSON ['Two looks agree: seller gstin on the e-way bill']
```

## Three official e-way bills, in full

```
p32 valid_until     not scored   looks ['2022-12-03', '2022-03-03', '2022-12-03']  accepted
p32 distance_km     not scored   looks ['0.0', '12.4', '0.0']  accepted
p32 invoice_number  not scored   looks ['131564210258', '131564210258', '131564210258']  accepted
p32 seller_gstin    printed 29BTNPK6274K1ZK   looks ['26AHPKCTP1234B', '28AHPK1234A', '27EHPKZT4K2X', '26AHPKCTP1234B']  to a person
p32 buyer_gstin     printed 37BZNPM9430M1KL   looks ['26AHPKCTP1234B', '28AHPK1234A', '27EHPKZT4K2X', '26AHPKCTP1234B']  to a person
p32 invoice_value   not scored   looks ['1.29', '1.29', '1.28']  accepted
p32 vehicle_number  printed KA12BA1234   looks ['KA12B123412345', '2A12A12345', 'KA12BH12541254S']  to a person
p46 invoice_date    printed None   looks ['2022-12-03', '2022-12-03', 'None']  accepted wrong
p46 seller_gstin    printed 29BTNPK6274K1ZK   looks ['29BTPK6274K1ZK', '29BTNPK6274K1ZK', '29BTNPK6274K1ZKVIJAYTRADERS', '29BTPK6274K1ZKVILAYTRADERS']  to a person
p46 buyer_gstin     printed 37BZNPM9430M1KL   looks ['37BZNPM9430M1KL', '37BZNPM9430M1KL', '37BZNPM9430M1KLNICTECHNICALTEAM', '37BZNPM9430M1KLNICTECHNICALTEAM']  to a person
p46 vehicle_number  printed KA12BE2345   looks ['KA12BE23453463', 'KA12BE2345346303122022', 'KA12BE2345346303122022']  accepted wrong
p80 invoice_number  printed HJ73D   looks ['HJ73D', 'H73D', 'H73D']  accepted wrong
p80 seller_gstin    printed None   looks ['URPJBASAVANNI', 'URP', 'URPBASAVANNI', 'URPBASAVANNI']  to a person
p80 buyer_gstin     printed 37BZNPM9430M1KL   looks ['37BZNPM9430M1KLNICTECHNICALTEAM', '37BZNPM9430M1KL', '37BZNPM9430M1KLNICTECHNICALTEAM', 'GSTIN37BZNPM9430M1KLNICTECHNICALTEAM']  to a person
first run, the rules of the workflow: {'alone right': 18, 'alone wrong': 8, 'accepted right': 16, 'accepted wrong': 3, 'to a person': 7}
p32 valid_until     not scored   looks ['2022-12-03', '2022-03-03', '2022-12-03']  accepted
p32 distance_km     not scored   looks ['None', '12.4', 'None']  to a person
p32 invoice_number  not scored   looks ['None', 'None', 'None']  to a person
p32 seller_gstin    printed 29BTNPK6274K1ZK   looks ['26AHPKCTP1234B', '28AHPK1234A', '27EHPKZT4K2X', '26AHPKCTP1234B']  to a person
p32 buyer_gstin     printed 37BZNPM9430M1KL   looks ['26AHPKCTP1234B', '28AHPK1234A', '27EHPKZT4K2X', '26AHPKCTP1234B']  to a person
p32 invoice_value   not scored   looks ['1.29', '1.29', '1.28']  accepted
p32 vehicle_number  printed KA12BA1234   looks ['KA12B1234', '2A12A12345', 'KA12BH1254']  to a person
p46 invoice_date    printed None   looks ['2022-12-03', '2022-12-03', 'None']  accepted wrong
p46 seller_gstin    printed 29BTNPK6274K1ZK   looks ['29BTPK6274K1ZK', '29BTNPK6274K1ZK', '29BTNPK6274K1ZK', '29BTPK6274K1ZKVILAYTRADERS']  to a person
p46 buyer_gstin     printed 37BZNPM9430M1KL   looks ['37BZNPM9430M1KL', '37BZNPM9430M1KL', '37BZNPM9430M1KL', '37BZNPM9430M1KL']  to a person
p80 invoice_number  printed HJ73D   looks ['HJ73D', 'H73D', 'H73D']  accepted wrong
p80 seller_gstin    printed None   looks ['URPJBASAVANNI', 'URP', 'URPBASAVANNI', 'URPBASAVANNI']  to a person
p80 buyer_gstin     printed 37BZNPM9430M1KL   looks ['37BZNPM9430M1KL', '37BZNPM9430M1KL', '37BZNPM9430M1KL', '37BZNPM9430M1KL']  to a person
with realform.py, made afterwards: {'alone right': 20, 'alone wrong': 6, 'accepted right': 17, 'accepted wrong': 2, 'to a person': 7}
```

## The notes for the clerk, in full

```
notes: 42 trucks. Text by Patram accepted at once 39, after one correction 0, plain engine sentences 3
  Patram alone (values only)   names the wrong value 9/19   note with a false value 10/42   tells a problem truck to go 26/26
  engine, then Patram          names the wrong value 19/19   note with a false value 0/42   tells a problem truck to go 0/26
  reasons for refusing a text: {'the text is longer than # words': 2, '# does not stand on the e-way bill': 2, 'it speaks of several repairs, but there is only one': 2}
```
