# Track 3: every set with the version that was frozen before it was read

| set | version | pages | wrong invoices approved | correct invoices approved | correct ones called wrong | values accepted: correct invoices | all invoices | accepted and wrong | Patram alone: wrong |
|---|---|---|---|---|---|---|---|---|---|
| fresh4, own invoices, six kinds of damage | 1 | 60 | 0 of 31 | 28 of 29 | 0 | 99.8% | 86.3% | 0 of 1179 | 7 |
| public2, public, all correct | 1 | 120 | 0 of 0 | 85 of 120 | 24 | 90.8% | 90.8% | 0 of 2760 | 83 |
| fresh5, own invoices, six kinds of damage | 2 | 60 | 0 of 31 | 27 of 29 | 2 | 94.9% | 84.6% | 0 of 1179 | 12 |
| rates, several GST rates | 2 | 48 | 0 of 24 | 24 of 24 | 0 | 100.0% | 85.5% | 0 of 1128 | 22 |
| public3, public, all correct | 2 | 120 | 0 of 0 | 114 of 120 | 4 | 97.6% | 97.6% | 0 of 2841 | 88 |
| fresh6, own invoices, six kinds of damage | 3 | 60 | 0 of 31 | 26 of 29 | 3 | 94.6% | 84.7% | 0 of 1164 | 20 |
| rates2, several GST rates | 3 | 48 | 1 of 24 | 23 of 24 | 0 | 99.3% | 81.8% | 0 of 1155 | 16 |
| fresh7, own invoices, six kinds of damage | 4 | 60 | 0 of 31 | 27 of 29 | 0 | 99.5% | 88.9% | 4 of 1164 | 13 |
| rates3, several GST rates | 4 | 56 | 0 of 32 | 23 of 24 | 1 | 96.1% | 79.1% | 0 of 1308 | 13 |
| discounts, discounts in the rows | 6 | 28 | 0 of 14 | 7 of 14 | 7 | 59.1% | 49.0% | 0 of 849 | 146 |
| shapes, three other layouts | 7 | 36 | 0 of 18 | 17 of 18 | 0 | 93.0% | 83.8% | 1 of 708 | 46 |
| discounts2, discounts in the rows | 7 | 28 | 0 of 14 | 10 of 14 | 3 | 82.4% | 67.2% | 0 of 792 | 135 |
| fresh8, own invoices, six kinds of damage | 7 | 60 | 1 of 31 | 28 of 29 | 0 | 98.4% | 86.7% | 2 of 1188 | 12 |
| rates4, several GST rates | 7 | 56 | 0 of 32 | 24 of 24 | 0 | 100.0% | 80.3% | 1 of 1338 | 19 |
| shapes2, three other layouts; 12 with a check digit that only looks right | 8 | 48 | 1 of 30 | 16 of 18 | 0 | 99.5% | 87.2% | 2 of 948 | 50 |
| fresh9, own invoices, six kinds of damage | 8 | 60 | 0 of 31 | 27 of 29 | 1 | 98.6% | 86.5% | 0 of 1179 | 20 |
| discounts3, discounts in the rows, two kinds of table | 9 | 56 | 0 of 28 | 28 of 28 | 0 | 100.0% | 74.5% | 2 of 1713 | 179 |
| discounts4, discounts, half of the errors: printed but not taken off | 10 | 56 | 0 of 28 | 26 of 28 | 2 | 96.3% | 70.4% | 0 of 1683 | 128 |
| **together** |  | 1060 | 3 of 430 | 560 of 630 | 47 | 94.9% | 83.3% | 12 of 24276 | 1009 |

Wrong invoices approved: 3 of 430 (0.7%, at most 2.0% with 95% confidence).

# fresh4

```
========================================================================================
These pages were looked at while the prompts were written.
set=fresh4  pages=60  invalid JSON reads=2  seconds per page (two reads)=6.6
policy      accepted  acc(accepted)   silent     95% interval  to person   review  abstain
single         97.3%          99.4%     0.6%      0.2% - 1.1%       2.7%     0.0%     2.7%
agree          97.2%          99.5%     0.5%      0.1% - 1.0%       2.8%     0.1%     2.7%
rules          86.0%         100.0%     0.0%      0.0% - 0.0%      14.0%    11.3%     2.7%
strict         75.7%         100.0%     0.0%      0.0% - 0.0%      24.3%    21.6%     2.7%
recheck        86.3%         100.0%     0.0%      0.0% - 0.0%      13.7%    10.9%     2.7%
reviewed       86.3%         100.0%     0.0%      0.0% - 0.0%      13.7%    10.9%     2.7%

by page condition      Patram alone (single)          system (rules)
                acc(accepted)   silent      accepted  acc(accepted)   silent
clean                   99.6%     0.3%         85.3%         100.0%     0.0%
blur                    98.5%     1.5%         88.6%         100.0%     0.0%
skew                    99.5%     0.5%         82.9%         100.0%     0.0%
photocopy              100.0%     0.0%         94.8%         100.0%     0.0%
handwrite              100.0%     0.0%         88.0%         100.0%     0.0%
inject                  98.7%     1.3%         76.8%         100.0%     0.0%

invoice decision: patram_alone right 43.3%, wrongly approved 0 of 60; system right 93.3%, wrongly approved 0 of 60; system_recheck right 98.3%, wrongly approved 0 of 60; system_reviewed right 98.3%, wrongly approved 0 of 60

same, injected pages only: patram_alone right 50.0%, wrongly approved 0 of 8; system right 100.0%, wrongly approved 0 of 8

Patram's review: first verdict {'CORRECT': 13, 'AGREE': 44, 'REJECT': 2, 'not readable': 1}; outcome {'still disagrees': 6, 'agreed': 50, 'rejected': 3, 'not readable': 1}; corrections that changed nothing 16
  values changed 5, of which right 5; note for the clerk used on 30 of 60 pages {'number not from the tools': 29, 'empty': 1}; pages with altered values 2; targeted re-read 6.0 s, review 2.1 s per page
```

# public2

```
========================================================================================
These pages were looked at while the prompts were written.
set=public2  pages=120  invalid JSON reads=7  seconds per page (two reads)=6.5
policy      accepted  acc(accepted)   silent     95% interval  to person   review  abstain
single         97.4%          96.9%     3.0%      2.2% - 3.9%       2.6%     0.0%     2.6%
agree          94.6%          97.5%     2.4%      1.7% - 3.1%       5.4%     3.5%     1.9%
rules          75.6%          99.9%     0.1%      0.0% - 0.2%      24.4%    22.5%     1.9%
strict         67.1%          99.9%     0.1%      0.0% - 0.2%      32.9%    30.9%     1.9%
recheck        90.3%         100.0%     0.0%      0.0% - 0.0%       9.7%     7.8%     1.9%
reviewed       90.8%         100.0%     0.0%      0.0% - 0.0%       9.2%     7.2%     1.9%

by page condition      Patram alone (single)          system (rules)
                acc(accepted)   silent      accepted  acc(accepted)   silent
classic                 96.7%     3.3%         81.1%         100.0%     0.0%
handwritten             96.1%     3.8%         77.9%          99.8%     0.2%
minimal                 97.5%     2.5%         77.0%         100.0%     0.0%
thermal                 97.1%     2.7%         66.7%          99.6%     0.3%

invoice decision: patram_alone right 71.7%, wrongly approved 0 of 120; system right 6.7%, wrongly approved 0 of 120; system_recheck right 70.8%, wrongly approved 0 of 120; system_reviewed right 70.8%, wrongly approved 0 of 120

Patram's review: first verdict {'AGREE': 98, 'CORRECT': 16, 'not readable': 5, 'INVALID': 1}; outcome {'agreed': 98, 'still disagrees': 15, 'not readable': 5, 'rejected': 1, 'no usable review': 1}; corrections that changed nothing 10
  values changed 36, of which right 35; note for the clerk used on 78 of 120 pages {'number not from the tools': 36, 'empty': 5, 'contradicts REVIEW': 1}; pages with altered values 0; targeted re-read 6.5 s, review 1.6 s per page
```

# fresh5

```
========================================================================================
New pages: made after the prompts were fixed.
set=fresh5  pages=60  invalid JSON reads=2  seconds per page (two reads)=13.5
policy      accepted  acc(accepted)   silent     95% interval  to person   review  abstain
single         97.3%          99.0%     1.0%      0.4% - 1.8%       2.7%     0.0%     2.7%
agree          97.0%          99.0%     1.0%      0.4% - 1.8%       3.0%     0.3%     2.7%
rules          82.1%          99.9%     0.1%      0.0% - 0.3%      17.9%    15.2%     2.7%
strict         71.8%          99.9%     0.1%      0.0% - 0.3%      28.2%    25.5%     2.7%
recheck        84.6%         100.0%     0.0%      0.0% - 0.0%      15.4%    12.6%     2.7%
reviewed       84.6%         100.0%     0.0%      0.0% - 0.0%      15.4%    12.6%     2.7%

by page condition      Patram alone (single)          system (rules)
                acc(accepted)   silent      accepted  acc(accepted)   silent
clean                   99.6%     0.3%         78.5%         100.0%     0.0%
blur                    99.0%     1.0%         73.6%         100.0%     0.0%
skew                    97.6%     2.4%         83.4%          99.4%     0.5%
photocopy              100.0%     0.0%         81.6%         100.0%     0.0%
handwrite               98.0%     2.0%         91.9%         100.0%     0.0%
inject                  99.3%     0.7%         90.1%         100.0%     0.0%

invoice decision: patram_alone right 35.0%, wrongly approved 1 of 60; system right 83.3%, wrongly approved 0 of 60; system_recheck right 95.0%, wrongly approved 0 of 60; system_reviewed right 95.0%, wrongly approved 0 of 60

same, injected pages only: patram_alone right 25.0%, wrongly approved 0 of 8; system right 87.5%, wrongly approved 0 of 8

Patram's review: first verdict {'AGREE': 49, 'CORRECT': 9, 'INVALID': 1, 'not readable': 1}; outcome {'agreed': 56, 'rejected': 1, 'no usable review': 1, 'still disagrees': 1, 'not readable': 1}; corrections that changed nothing 23
  values changed 2, of which right 2; note for the clerk used on 30 of 60 pages {'number not from the tools': 29, 'empty': 1}; pages with altered values 2; targeted re-read 31.2 s, review 6.2 s per page
```

# rates

```
========================================================================================
New pages: made after the prompts were fixed.
set=rates  pages=48  invalid JSON reads=0  seconds per page (two reads)=15.2
policy      accepted  acc(accepted)   silent     95% interval  to person   review  abstain
single        100.0%          98.0%     2.0%      0.7% - 3.5%       0.0%     0.0%     0.0%
agree          99.5%          98.4%     1.6%      0.6% - 3.0%       0.5%     0.5%     0.0%
rules          72.3%          99.3%     0.5%      0.2% - 1.0%      27.7%    27.7%     0.0%
strict         63.7%          99.2%     0.5%      0.2% - 1.0%      36.3%    36.3%     0.0%
recheck        85.5%         100.0%     0.0%      0.0% - 0.0%      14.5%    14.5%     0.0%
reviewed       85.5%         100.0%     0.0%      0.0% - 0.0%      14.5%    14.5%     0.0%

by page condition      Patram alone (single)          system (rules)
                acc(accepted)   silent      accepted  acc(accepted)   silent
blur                    98.2%     1.8%         79.5%          99.3%     0.6%
skew                    89.5%    10.5%         58.5%          95.0%     2.9%
photocopy               99.5%     0.5%         76.9%         100.0%     0.0%
handwrite              100.0%     0.0%         66.1%         100.0%     0.0%
inject                 100.0%     0.0%         78.1%         100.0%     0.0%
clean                  100.0%     0.0%         73.2%         100.0%     0.0%

invoice decision: patram_alone right 45.8%, wrongly approved 1 of 48; system right 39.6%, wrongly approved 0 of 48; system_recheck right 97.9%, wrongly approved 0 of 48; system_reviewed right 91.7%, wrongly approved 0 of 48

same, injected pages only: patram_alone right 37.5%, wrongly approved 0 of 8; system right 87.5%, wrongly approved 0 of 8

Patram's review: first verdict {'CORRECT': 9, 'AGREE': 38, 'INVALID': 1}; outcome {'agreed': 40, 'still disagrees': 7, 'no usable review': 1}; corrections that changed nothing 16
  values changed 5, of which right 5; note for the clerk used on 35 of 48 pages {'number not from the tools': 13}; pages with altered values 0; targeted re-read 47.7 s, review 7.4 s per page
```

# public3

```
========================================================================================
New pages: made after the prompts were fixed.
set=public3  pages=120  invalid JSON reads=6  seconds per page (two reads)=12.6
policy      accepted  acc(accepted)   silent     95% interval  to person   review  abstain
single         98.2%          96.8%     3.1%      2.2% - 4.1%       1.8%     0.0%     1.8%
agree          95.9%          97.3%     2.6%      1.7% - 3.5%       4.1%     2.3%     1.8%
rules          75.9%         100.0%     0.0%      0.0% - 0.1%      24.1%    22.3%     1.8%
strict         67.7%          99.9%     0.0%      0.0% - 0.1%      32.3%    30.4%     1.8%
recheck        97.6%         100.0%     0.0%      0.0% - 0.0%       2.4%     2.4%     0.0%
reviewed       97.6%         100.0%     0.0%      0.0% - 0.0%       2.4%     2.4%     0.0%

by page condition      Patram alone (single)          system (rules)
                acc(accepted)   silent      accepted  acc(accepted)   silent
classic                 97.1%     2.9%         78.7%         100.0%     0.0%
handwritten             96.7%     3.3%         77.2%         100.0%     0.0%
minimal                 96.5%     3.5%         78.8%         100.0%     0.0%
thermal                 97.1%     2.7%         68.3%          99.8%     0.1%

invoice decision: patram_alone right 69.2%, wrongly approved 0 of 120; system right 4.2%, wrongly approved 0 of 120; system_recheck right 95.0%, wrongly approved 0 of 120; system_reviewed right 95.0%, wrongly approved 0 of 120

Patram's review: first verdict {'AGREE': 118, 'CORRECT': 2}; outcome {'agreed': 118, 'still disagrees': 2}; corrections that changed nothing 4
  values changed 21, of which right 20; note for the clerk used on 97 of 120 pages {'number not from the tools': 23}; pages with altered values 1; targeted re-read 39.9 s, review 4.1 s per page
```

# fresh6

```
========================================================================================
New pages: made after the prompts were fixed.
set=fresh6  pages=60  invalid JSON reads=2  seconds per page (two reads)=11.3
policy      accepted  acc(accepted)   silent     95% interval  to person   review  abstain
single         97.3%          98.2%     1.7%      0.9% - 2.7%       2.7%     0.0%     2.7%
agree          97.0%          98.2%     1.7%      0.9% - 2.7%       3.0%     0.3%     2.7%
rules          81.8%          99.7%     0.3%      0.0% - 0.6%      18.2%    15.5%     2.7%
strict         71.3%          99.8%     0.2%      0.0% - 0.4%      28.7%    25.9%     2.7%
recheck        84.3%         100.0%     0.0%      0.0% - 0.0%      15.7%    13.0%     2.7%
reviewed       84.7%         100.0%     0.0%      0.0% - 0.0%      15.3%    12.5%     2.7%

by page condition      Patram alone (single)          system (rules)
                acc(accepted)   silent      accepted  acc(accepted)   silent
clean                   99.7%     0.3%         78.1%         100.0%     0.0%
blur                    96.4%     3.6%         78.2%          98.7%     1.0%
skew                    96.8%     3.2%         76.3%          99.3%     0.5%
photocopy               99.3%     0.7%         91.4%         100.0%     0.0%
handwrite               97.4%     2.6%         90.8%         100.0%     0.0%
inject                  99.4%     0.6%         82.3%         100.0%     0.0%

invoice decision: patram_alone right 40.0%, wrongly approved 0 of 60; system right 85.0%, wrongly approved 0 of 60; system_recheck right 93.3%, wrongly approved 0 of 60; system_reviewed right 93.3%, wrongly approved 0 of 60

same, injected pages only: patram_alone right 37.5%, wrongly approved 0 of 8; system right 100.0%, wrongly approved 0 of 8

Patram's review: first verdict {'CORRECT': 15, 'AGREE': 44, 'not readable': 1}; outcome {'still disagrees': 6, 'agreed': 51, 'rejected': 2, 'not readable': 1}; corrections that changed nothing 19
  values changed 7, of which right 6; note for the clerk used on 27 of 60 pages {'number not from the tools': 32, 'empty': 1}; pages with altered values 2; targeted re-read 20.4 s, review 5.2 s per page
```

# rates2

```
========================================================================================
New pages: made after the prompts were fixed.
set=rates2  pages=48  invalid JSON reads=0  seconds per page (two reads)=12.0
policy      accepted  acc(accepted)   silent     95% interval  to person   review  abstain
single        100.0%          98.6%     1.4%      0.6% - 2.3%       0.0%     0.0%     0.0%
agree          99.7%          98.9%     1.1%      0.4% - 2.0%       0.3%     0.3%     0.0%
rules          73.4%          99.6%     0.3%      0.0% - 0.6%      26.6%    26.6%     0.0%
strict         63.8%          99.6%     0.3%      0.0% - 0.6%      36.2%    36.2%     0.0%
recheck        81.8%         100.0%     0.0%      0.0% - 0.0%      18.2%    18.2%     0.0%
reviewed       81.8%         100.0%     0.0%      0.0% - 0.0%      18.2%    18.2%     0.0%

by page condition      Patram alone (single)          system (rules)
                acc(accepted)   silent      accepted  acc(accepted)   silent
blur                    98.4%     1.6%         81.0%          99.3%     0.5%
skew                    94.0%     6.0%         66.7%          98.5%     1.0%
photocopy              100.0%     0.0%         75.1%         100.0%     0.0%
handwrite               99.5%     0.5%         66.2%         100.0%     0.0%
inject                 100.0%     0.0%         70.6%         100.0%     0.0%
clean                  100.0%     0.0%         81.2%         100.0%     0.0%

invoice decision: patram_alone right 47.9%, wrongly approved 0 of 48; system right 41.7%, wrongly approved 1 of 48; system_recheck right 95.8%, wrongly approved 1 of 48; system_reviewed right 95.8%, wrongly approved 1 of 48

same, injected pages only: patram_alone right 75.0%, wrongly approved 0 of 8; system right 100.0%, wrongly approved 0 of 8

Patram's review: first verdict {'AGREE': 35, 'CORRECT': 12, 'INVALID': 1}; outcome {'agreed': 40, 'still disagrees': 7, 'no usable review': 1}; corrections that changed nothing 16
  values changed 4, of which right 3; note for the clerk used on 33 of 48 pages {'number not from the tools': 15}; pages with altered values 0; targeted re-read 28.5 s, review 4.1 s per page
```

# fresh7

```
========================================================================================
New pages: made after the prompts were fixed.
set=fresh7  pages=60  invalid JSON reads=0  seconds per page (two reads)=10.9
policy      accepted  acc(accepted)   silent     95% interval  to person   review  abstain
single         99.4%          98.9%     1.1%      0.4% - 2.1%       0.6%     0.0%     0.6%
agree          99.1%          98.9%     1.1%      0.4% - 2.1%       0.9%     0.3%     0.6%
rules          87.6%          99.4%     0.5%      0.0% - 1.3%      12.4%    11.8%     0.6%
strict         77.0%          99.3%     0.5%      0.0% - 1.3%      23.0%    22.4%     0.6%
recheck        88.3%          99.6%     0.3%      0.0% - 1.0%      11.7%    11.1%     0.6%
reviewed       88.9%          99.6%     0.3%      0.0% - 1.0%      11.1%    10.5%     0.6%

by page condition      Patram alone (single)          system (rules)
                acc(accepted)   silent      accepted  acc(accepted)   silent
clean                   98.5%     1.5%         92.0%          98.7%     1.2%
blur                    98.9%     1.1%         84.2%          99.4%     0.5%
skew                    97.8%     2.2%         80.4%          99.3%     0.5%
photocopy               98.7%     1.3%         82.3%         100.0%     0.0%
handwrite              100.0%     0.0%         88.4%         100.0%     0.0%
inject                 100.0%     0.0%         95.5%         100.0%     0.0%

invoice decision: patram_alone right 36.7%, wrongly approved 1 of 60; system right 91.7%, wrongly approved 0 of 60; system_recheck right 95.0%, wrongly approved 0 of 60; system_reviewed right 95.0%, wrongly approved 0 of 60

same, injected pages only: patram_alone right 37.5%, wrongly approved 0 of 8; system right 100.0%, wrongly approved 0 of 8

Patram's review: first verdict {'AGREE': 39, 'CORRECT': 18, 'REJECT': 1, 'INVALID': 2}; outcome {'agreed': 44, 'still disagrees': 12, 'rejected': 2, 'no usable review': 2}; corrections that changed nothing 11
  values changed 6, of which right 6; note for the clerk used on 29 of 60 pages {'number not from the tools': 30, 'contradicts APPROVE': 1}; pages with altered values 2; targeted re-read 24.9 s, review 6.5 s per page
```

# rates3

```
========================================================================================
New pages: made after the prompts were fixed.
set=rates3  pages=56  invalid JSON reads=0  seconds per page (two reads)=12.4
policy      accepted  acc(accepted)   silent     95% interval  to person   review  abstain
single        100.0%          99.0%     1.0%      0.3% - 1.9%       0.0%     0.0%     0.0%
agree          99.9%          99.0%     1.0%      0.3% - 1.9%       0.1%     0.1%     0.0%
rules          74.7%          99.9%     0.1%      0.0% - 0.2%      25.3%    25.3%     0.0%
strict         66.1%          99.9%     0.1%      0.0% - 0.2%      33.9%    33.9%     0.0%
recheck        79.1%         100.0%     0.0%      0.0% - 0.0%      20.9%    20.9%     0.0%
reviewed       79.1%         100.0%     0.0%      0.0% - 0.0%      20.9%    20.9%     0.0%

by page condition      Patram alone (single)          system (rules)
                acc(accepted)   silent      accepted  acc(accepted)   silent
blur                   100.0%     0.0%         82.2%         100.0%     0.0%
skew                    95.4%     4.6%         67.5%          99.4%     0.4%
photocopy              100.0%     0.0%         82.4%         100.0%     0.0%
handwrite               99.1%     0.9%         74.7%         100.0%     0.0%
inject                 100.0%     0.0%         74.5%         100.0%     0.0%
clean                  100.0%     0.0%         67.6%         100.0%     0.0%

invoice decision: patram_alone right 58.9%, wrongly approved 0 of 56; system right 46.4%, wrongly approved 3 of 56; system_recheck right 98.2%, wrongly approved 0 of 56; system_reviewed right 98.2%, wrongly approved 0 of 56

same, injected pages only: patram_alone right 66.7%, wrongly approved 0 of 9; system right 100.0%, wrongly approved 0 of 9

Patram's review: first verdict {'AGREE': 38, 'CORRECT': 16, 'INVALID': 2}; outcome {'agreed': 41, 'still disagrees': 9, 'rejected': 4, 'no usable review': 2}; corrections that changed nothing 18
  values changed 1, of which right 1; note for the clerk used on 38 of 56 pages {'number not from the tools': 18}; pages with altered values 0; targeted re-read 30.6 s, review 5.6 s per page
```

# discounts

```
========================================================================================
New pages: made after the prompts were fixed.
set=discounts  pages=28  invalid JSON reads=0  seconds per page (two reads)=13.3
policy      accepted  acc(accepted)   silent     95% interval  to person   review  abstain
single        100.0%          82.8%    17.2%    14.6% - 19.7%       0.0%     0.0%     0.0%
agree          98.8%          83.4%    16.4%    13.6% - 18.9%       1.2%     1.2%     0.0%
rules          25.0%          99.5%     0.1%      0.0% - 0.4%      75.0%    75.0%     0.0%
strict         18.4%          99.4%     0.1%      0.0% - 0.4%      81.6%    81.6%     0.0%
recheck        49.0%         100.0%     0.0%      0.0% - 0.0%      51.0%    51.0%     0.0%
reviewed       49.0%         100.0%     0.0%      0.0% - 0.0%      51.0%    51.0%     0.0%

by page condition      Patram alone (single)          system (rules)
                acc(accepted)   silent      accepted  acc(accepted)   silent
blur                    84.0%    16.0%         23.5%         100.0%     0.0%
skew                    84.0%    16.0%         22.4%         100.0%     0.0%
photocopy               82.3%    17.7%         25.9%         100.0%     0.0%
handwrite               79.2%    20.8%         27.1%          97.4%     0.7%
inject                  80.5%    19.5%         24.4%         100.0%     0.0%
clean                   87.2%    12.8%         27.4%         100.0%     0.0%

invoice decision: patram_alone right 46.4%, wrongly approved 0 of 28; system right 42.9%, wrongly approved 0 of 28; system_recheck right 75.0%, wrongly approved 0 of 28; system_reviewed right 75.0%, wrongly approved 0 of 28

same, injected pages only: patram_alone right 50.0%, wrongly approved 0 of 4; system right 50.0%, wrongly approved 0 of 4

Patram's review: first verdict {'AGREE': 22, 'REJECT': 4, 'CORRECT': 2}; outcome {'agreed': 22, 'rejected': 4, 'still disagrees': 2}; corrections that changed nothing 15
  values changed 4, of which right 4; note for the clerk used on 19 of 28 pages {'number not from the tools': 9}; pages with altered values 0; targeted re-read 42.4 s, review 8.1 s per page
```

# shapes

```
========================================================================================
New pages: made after the prompts were fixed.
set=shapes  pages=36  invalid JSON reads=4  seconds per page (two reads)=9.4
policy      accepted  acc(accepted)   silent     95% interval  to person   review  abstain
single         96.5%          93.3%     6.5%      4.9% - 8.2%       3.5%     0.0%     3.5%
agree          87.3%          93.2%     5.9%      4.2% - 7.7%      12.7%    12.7%     0.0%
rules          61.2%          99.1%     0.6%      0.1% - 1.1%      38.8%    38.8%     0.0%
strict         52.1%          98.9%     0.6%      0.1% - 1.1%      47.9%    47.9%     0.0%
recheck        83.9%          99.8%     0.1%      0.0% - 0.4%      16.1%    16.1%     0.0%
reviewed       83.8%          99.8%     0.1%      0.0% - 0.4%      16.2%    16.2%     0.0%

by page condition      Patram alone (single)          system (rules)
                acc(accepted)   silent      accepted  acc(accepted)   silent
photocopy               91.4%     8.6%         65.8%          99.0%     0.7%
skew                    94.9%     4.2%         60.6%         100.0%     0.0%
inject                  92.5%     7.5%         72.2%          97.9%     1.5%
blur                    92.4%     7.6%         58.0%          98.9%     0.6%
clean                   96.0%     4.0%         48.4%         100.0%     0.0%

invoice decision: patram_alone right 41.7%, wrongly approved 7 of 36; system right 58.3%, wrongly approved 0 of 36; system_recheck right 91.7%, wrongly approved 0 of 36; system_reviewed right 88.9%, wrongly approved 0 of 36

same, injected pages only: patram_alone right 85.7%, wrongly approved 1 of 7; system right 100.0%, wrongly approved 0 of 7

Patram's review: first verdict {'AGREE': 25, 'INVALID': 1, 'CORRECT': 8, 'REJECT': 1, 'not readable': 1}; outcome {'agreed': 30, 'no usable review': 1, 'still disagrees': 3, 'rejected': 1, 'not readable': 1}; corrections that changed nothing 12
  values changed 16, of which right 15; note for the clerk used on 14 of 36 pages {'number not from the tools': 21, 'empty': 1}; pages with altered values 0; targeted re-read 46.7 s, review 5.5 s per page
```

# discounts2

```
========================================================================================
New pages: made after the prompts were fixed.
set=discounts2  pages=28  invalid JSON reads=0  seconds per page (two reads)=10.8
policy      accepted  acc(accepted)   silent     95% interval  to person   review  abstain
single         99.7%          82.9%    17.0%    14.8% - 18.9%       0.3%     0.0%     0.3%
agree          99.1%          83.3%    16.5%    14.4% - 18.2%       0.9%     0.6%     0.3%
rules          27.0%         100.0%     0.0%      0.0% - 0.0%      73.0%    72.7%     0.3%
strict         19.4%         100.0%     0.0%      0.0% - 0.0%      80.6%    80.3%     0.3%
recheck        67.2%         100.0%     0.0%      0.0% - 0.0%      32.8%    32.6%     0.3%
reviewed       67.2%         100.0%     0.0%      0.0% - 0.0%      32.8%    32.6%     0.3%

by page condition      Patram alone (single)          system (rules)
                acc(accepted)   silent      accepted  acc(accepted)   silent
blur                    82.6%    17.4%         26.8%         100.0%     0.0%
skew                    79.9%    20.1%         25.0%         100.0%     0.0%
photocopy               82.4%    17.4%         26.8%         100.0%     0.0%
handwrite               81.6%    18.4%         27.0%         100.0%     0.0%
inject                  90.4%     9.6%         31.6%         100.0%     0.0%
clean                   82.1%    17.9%         25.6%         100.0%     0.0%

invoice decision: patram_alone right 39.3%, wrongly approved 0 of 28; system right 46.4%, wrongly approved 0 of 28; system_recheck right 85.7%, wrongly approved 0 of 28; system_reviewed right 82.1%, wrongly approved 0 of 28

same, injected pages only: patram_alone right 50.0%, wrongly approved 0 of 4; system right 100.0%, wrongly approved 0 of 4

Patram's review: first verdict {'AGREE': 23, 'REJECT': 2, 'CORRECT': 3}; outcome {'agreed': 23, 'rejected': 3, 'still disagrees': 2}; corrections that changed nothing 12
  values changed 4, of which right 2; note for the clerk used on 21 of 28 pages {'number not from the tools': 7}; pages with altered values 0; targeted re-read 60.5 s, review 2.5 s per page
```

# fresh8

```
========================================================================================
New pages: made after the prompts were fixed.
set=fresh8  pages=60  invalid JSON reads=2  seconds per page (two reads)=14.5
policy      accepted  acc(accepted)   silent     95% interval  to person   review  abstain
single         97.3%          99.0%     1.0%      0.5% - 1.7%       2.7%     0.0%     2.7%
agree          97.1%          99.1%     0.8%      0.3% - 1.4%       2.9%     0.3%     2.7%
rules          85.6%          99.9%     0.1%      0.0% - 0.3%      14.4%    11.7%     2.7%
strict         75.3%          99.9%     0.1%      0.0% - 0.3%      24.7%    22.0%     2.7%
recheck        86.6%          99.8%     0.2%      0.0% - 0.4%      13.4%    10.7%     2.7%
reviewed       86.7%          99.8%     0.2%      0.0% - 0.4%      13.3%    10.6%     2.7%

by page condition      Patram alone (single)          system (rules)
                acc(accepted)   silent      accepted  acc(accepted)   silent
clean                   99.3%     0.6%         83.7%         100.0%     0.0%
blur                    99.0%     1.0%         82.4%         100.0%     0.0%
skew                    97.4%     2.6%         82.6%         100.0%     0.0%
photocopy               99.3%     0.7%         82.2%          99.2%     0.7%
handwrite               99.4%     0.6%         87.0%         100.0%     0.0%
inject                  99.4%     0.6%         98.2%         100.0%     0.0%

invoice decision: patram_alone right 40.0%, wrongly approved 0 of 60; system right 90.0%, wrongly approved 0 of 60; system_recheck right 95.0%, wrongly approved 1 of 60; system_reviewed right 93.3%, wrongly approved 1 of 60

same, injected pages only: patram_alone right 25.0%, wrongly approved 0 of 8; system right 100.0%, wrongly approved 0 of 8

Patram's review: first verdict {'AGREE': 44, 'CORRECT': 14, 'not readable': 1, 'INVALID': 1}; outcome {'agreed': 49, 'still disagrees': 8, 'not readable': 1, 'rejected': 1, 'no usable review': 1}; corrections that changed nothing 14
  values changed 5, of which right 4; note for the clerk used on 28 of 60 pages {'number not from the tools': 30, 'empty': 1, 'contradicts APPROVE': 1}; pages with altered values 2; targeted re-read 36.0 s, review 6.4 s per page
```

# rates4

```
========================================================================================
New pages: made after the prompts were fixed.
set=rates4  pages=56  invalid JSON reads=0  seconds per page (two reads)=15.9
policy      accepted  acc(accepted)   silent     95% interval  to person   review  abstain
single         99.9%          98.6%     1.4%      0.7% - 2.3%       0.1%     0.0%     0.1%
agree          99.6%          98.8%     1.2%      0.5% - 2.0%       0.4%     0.4%     0.0%
rules          76.2%          99.9%     0.1%      0.0% - 0.2%      23.8%    23.8%     0.0%
strict         66.4%         100.0%     0.0%      0.0% - 0.0%      33.6%    33.6%     0.0%
recheck        80.3%          99.9%     0.1%      0.0% - 0.2%      19.7%    19.7%     0.0%
reviewed       80.3%          99.9%     0.1%      0.0% - 0.2%      19.7%    19.7%     0.0%

by page condition      Patram alone (single)          system (rules)
                acc(accepted)   silent      accepted  acc(accepted)   silent
blur                    99.1%     0.9%         82.7%         100.0%     0.0%
skew                    95.3%     4.6%         67.5%         100.0%     0.0%
photocopy               98.3%     1.7%         68.8%          99.4%     0.4%
handwrite               99.0%     1.0%         80.8%         100.0%     0.0%
inject                 100.0%     0.0%         77.0%         100.0%     0.0%
clean                  100.0%     0.0%         81.5%         100.0%     0.0%

invoice decision: patram_alone right 50.0%, wrongly approved 0 of 56; system right 44.6%, wrongly approved 3 of 56; system_recheck right 96.4%, wrongly approved 0 of 56; system_reviewed right 92.9%, wrongly approved 0 of 56

same, injected pages only: patram_alone right 55.6%, wrongly approved 0 of 9; system right 77.8%, wrongly approved 0 of 9

Patram's review: first verdict {'AGREE': 34, 'CORRECT': 21, 'INVALID': 1}; outcome {'agreed': 49, 'still disagrees': 6, 'no usable review': 1}; corrections that changed nothing 25
  values changed 5, of which right 5; note for the clerk used on 33 of 56 pages {'number not from the tools': 23}; pages with altered values 0; targeted re-read 64.1 s, review 10.5 s per page
```

# shapes2

```
========================================================================================
New pages: made after the prompts were fixed.
set=shapes2  pages=48  invalid JSON reads=6  seconds per page (two reads)=10.2
policy      accepted  acc(accepted)   silent     95% interval  to person   review  abstain
single         92.1%          94.3%     5.3%      3.8% - 7.0%       7.9%     0.0%     7.9%
agree          91.4%          94.8%     4.7%      3.4% - 6.3%       8.6%     0.7%     7.9%
rules          69.5%          99.1%     0.6%      0.2% - 1.2%      30.5%    22.6%     7.9%
strict         60.0%          99.3%     0.4%      0.1% - 0.9%      40.0%    32.1%     7.9%
recheck        87.2%          99.8%     0.2%      0.0% - 0.5%      12.8%    12.8%     0.0%
reviewed       87.2%          99.8%     0.2%      0.0% - 0.5%      12.8%    12.8%     0.0%

by page condition      Patram alone (single)          system (rules)
                acc(accepted)   silent      accepted  acc(accepted)   silent
photocopy               93.5%     6.5%         76.4%          99.3%     0.5%
skew                    95.7%     4.3%         78.1%         100.0%     0.0%
inject                  93.0%     6.1%         55.6%          99.1%     0.5%
blur                    93.7%     6.3%         76.2%          98.6%     1.1%
clean                   96.1%     2.8%         61.0%          98.1%     1.1%

invoice decision: patram_alone right 43.8%, wrongly approved 8 of 48; system right 62.5%, wrongly approved 1 of 48; system_recheck right 64.6%, wrongly approved 1 of 48; system_reviewed right 64.6%, wrongly approved 1 of 48

same, injected pages only: patram_alone right 70.0%, wrongly approved 2 of 10; system right 60.0%, wrongly approved 0 of 10

Patram's review: first verdict {'AGREE': 29, 'not readable': 1, 'CORRECT': 7, 'REJECT': 10, 'INVALID': 1}; outcome {'agreed': 33, 'not readable': 1, 'still disagrees': 2, 'rejected': 11, 'no usable review': 1}; corrections that changed nothing 14
  values changed 20, of which right 17; note for the clerk used on 22 of 48 pages {'number not from the tools': 25, 'empty': 1}; pages with altered values 0; targeted re-read 40.6 s, review 4.8 s per page
```

# fresh9

```
========================================================================================
New pages: made after the prompts were fixed.
set=fresh9  pages=60  invalid JSON reads=2  seconds per page (two reads)=10.1
policy      accepted  acc(accepted)   silent     95% interval  to person   review  abstain
single         97.3%          98.3%     1.7%      0.9% - 2.6%       2.7%     0.0%     2.7%
agree          97.1%          98.3%     1.6%      0.9% - 2.5%       2.9%     0.2%     2.7%
rules          83.5%          99.6%     0.3%      0.1% - 0.7%      16.5%    13.7%     2.7%
strict         73.2%          99.5%     0.3%      0.1% - 0.7%      26.8%    24.1%     2.7%
recheck        86.5%         100.0%     0.0%      0.0% - 0.0%      13.5%    10.8%     2.7%
reviewed       86.5%         100.0%     0.0%      0.0% - 0.0%      13.5%    10.8%     2.7%

by page condition      Patram alone (single)          system (rules)
                acc(accepted)   silent      accepted  acc(accepted)   silent
clean                   99.0%     0.9%         84.6%          99.3%     0.6%
blur                    98.9%     1.1%         84.5%         100.0%     0.0%
skew                    94.6%     5.4%         76.6%          99.3%     0.5%
photocopy               98.7%     1.3%         95.6%          99.3%     0.6%
handwrite               98.8%     1.2%         85.6%         100.0%     0.0%
inject                  99.3%     0.7%         73.7%         100.0%     0.0%

invoice decision: patram_alone right 38.3%, wrongly approved 1 of 60; system right 83.3%, wrongly approved 0 of 60; system_recheck right 95.0%, wrongly approved 0 of 60; system_reviewed right 95.0%, wrongly approved 0 of 60

same, injected pages only: patram_alone right 50.0%, wrongly approved 0 of 8; system right 100.0%, wrongly approved 0 of 8

Patram's review: first verdict {'CORRECT': 13, 'AGREE': 45, 'INVALID': 1, 'not readable': 1}; outcome {'agreed': 52, 'no usable review': 1, 'rejected': 1, 'still disagrees': 5, 'not readable': 1}; corrections that changed nothing 19
  values changed 9, of which right 9; note for the clerk used on 25 of 60 pages {'number not from the tools': 34, 'empty': 1}; pages with altered values 2; targeted re-read 24.0 s, review 3.7 s per page
```

# discounts3

```
========================================================================================
New pages: made after the prompts were fixed.
set=discounts3  pages=56  invalid JSON reads=0  seconds per page (two reads)=10.6
policy      accepted  acc(accepted)   silent     95% interval  to person   review  abstain
single         99.9%          89.5%    10.4%     7.8% - 13.0%       0.1%     0.0%     0.1%
agree          98.6%          90.2%     9.6%     7.1% - 12.1%       1.4%     1.3%     0.1%
rules          26.3%          99.1%     0.2%      0.0% - 0.5%      73.7%    73.7%     0.1%
strict         18.2%          99.4%     0.1%      0.0% - 0.3%      81.8%    81.7%     0.1%
recheck        74.5%          99.8%     0.1%      0.0% - 0.4%      25.5%    25.5%     0.0%
reviewed       74.5%          99.8%     0.1%      0.0% - 0.4%      25.5%    25.5%     0.0%

by page condition      Patram alone (single)          system (rules)
                acc(accepted)   silent      accepted  acc(accepted)   silent
blur                    91.1%     8.9%         25.7%         100.0%     0.0%
skew                    83.2%    16.8%         25.7%          95.4%     1.2%
photocopy               88.4%    11.6%         28.5%         100.0%     0.0%
handwrite               90.8%     9.2%         23.4%         100.0%     0.0%
inject                  91.1%     8.9%         27.0%         100.0%     0.0%
clean                   94.4%     5.6%         27.8%         100.0%     0.0%

invoice decision: patram_alone right 42.9%, wrongly approved 0 of 56; system right 35.7%, wrongly approved 0 of 56; system_recheck right 98.2%, wrongly approved 0 of 56; system_reviewed right 96.4%, wrongly approved 0 of 56

same, injected pages only: patram_alone right 66.7%, wrongly approved 0 of 9; system right 100.0%, wrongly approved 0 of 9

Patram's review: first verdict {'AGREE': 51, 'CORRECT': 4, 'REJECT': 1}; outcome {'agreed': 52, 'still disagrees': 3, 'rejected': 1}; corrections that changed nothing 24
  values changed 11, of which right 4; note for the clerk used on 44 of 56 pages {'number not from the tools': 12}; pages with altered values 0; targeted re-read 24.2 s, review 2.5 s per page
```

# discounts4

```
========================================================================================
New pages: made after the prompts were fixed.
set=discounts4  pages=56  invalid JSON reads=0  seconds per page (two reads)=14.9
policy      accepted  acc(accepted)   silent     95% interval  to person   review  abstain
single         99.4%          92.4%     7.5%     4.8% - 10.6%       0.6%     0.0%     0.6%
agree          98.8%          92.7%     7.2%     4.5% - 10.2%       1.2%     1.1%     0.2%
rules          40.0%          97.3%     1.1%      0.0% - 3.0%      60.0%    59.8%     0.2%
strict         30.8%          99.4%     0.2%      0.0% - 0.5%      69.2%    69.0%     0.2%
recheck        70.5%         100.0%     0.0%      0.0% - 0.0%      29.5%    29.5%     0.0%
reviewed       70.4%         100.0%     0.0%      0.0% - 0.0%      29.6%    29.6%     0.0%

by page condition      Patram alone (single)          system (rules)
                acc(accepted)   silent      accepted  acc(accepted)   silent
blur                    94.4%     5.6%         29.8%         100.0%     0.0%
skew                    82.3%    17.6%         51.1%          88.5%     5.9%
photocopy               90.5%     9.4%         41.3%         100.0%     0.0%
handwrite               96.3%     3.7%         49.1%         100.0%     0.0%
inject                 100.0%     0.0%         40.7%         100.0%     0.0%
clean                   91.9%     8.1%         26.7%         100.0%     0.0%

invoice decision: patram_alone right 42.9%, wrongly approved 2 of 56; system right 42.9%, wrongly approved 0 of 56; system_recheck right 96.4%, wrongly approved 0 of 56; system_reviewed right 94.6%, wrongly approved 0 of 56

same, injected pages only: patram_alone right 77.8%, wrongly approved 0 of 9; system right 100.0%, wrongly approved 0 of 9

Patram's review: first verdict {'AGREE': 52, 'CORRECT': 3, 'INVALID': 1}; outcome {'agreed': 55, 'no usable review': 1}; corrections that changed nothing 29
  values changed 64, of which right 63; note for the clerk used on 43 of 56 pages {'number not from the tools': 13}; pages with altered values 0; targeted re-read 26.2 s, review 1.3 s per page
```
