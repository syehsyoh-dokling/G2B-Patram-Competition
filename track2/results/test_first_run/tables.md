## Track 2, test questions

### What each reading keeps of the page (71 pages, per cent of the printed words and numbers)

| reading | words | numbers | numbers on the 9 chart pages | numbers: clean print | numbers: scan | numbers: phone photo | numbers: messaging app | seconds a page |
|---|---|---|---|---|---|---|---|---|
| ocr | 98 | 98 | 85 | 95 | 100 | 100 | 100 | 2.0 |
| md | 99 | 98 | 83 | 96 | 100 | 100 | 98 | 3.2 |
| html | 94 | 93 | 41 | 86 | 100 | 100 | 91 | 6.5 |
| json | 99 | 100 | 98 | 99 | 100 | 100 | 100 | 5.0 |
| md+el | 100 | 100 | 100 | 100 | 100 | 100 | 100 | 5.8 |

### Finding the page (80 questions with an answer; Hindi questions translated by Patram)

| reading | index unit | text in the index | right page first | recall@1 | recall@3 (95% interval) | MRR |
|---|---|---|---|---|---|---|
| ocr | whole page | the page alone | 84 | 78 | 97 (93-100) | 0.91 |
| ocr | whole page | + document title | 85 | 79 | 98 (94-100) | 0.91 |
| ocr | pieces | the page alone | 74 | 68 | 97 (93-100) | 0.85 |
| ocr | pieces | + document title | 84 | 78 | 98 (94-100) | 0.90 |
| md | whole page | the page alone | 80 | 74 | 97 (93-100) | 0.89 |
| md | whole page | + document title | 82 | 76 | 98 (94-100) | 0.90 |
| md | whole page | + title + likely questions | 82 | 76 | 99 (96-100) | 0.91 |
| md | pieces | the page alone | 79 | 73 | 98 (94-100) | 0.88 |
| md | pieces | + document title | 82 | 76 | 98 (94-100) | 0.90 |
| md | pieces | + title + likely questions | 82 | 76 | 99 (96-100) | 0.90 |
| html | whole page | the page alone | 81 | 75 | 96 (92-99) | 0.89 |
| html | whole page | + document title | 82 | 76 | 96 (92-100) | 0.90 |
| html | whole page | + title + likely questions | 82 | 76 | 99 (96-100) | 0.91 |
| html | pieces | the page alone | 72 | 68 | 95 (89-100) | 0.84 |
| html | pieces | + document title | 76 | 70 | 95 (91-99) | 0.85 |
| html | pieces | + title + likely questions | 82 | 76 | 99 (96-100) | 0.90 |
| json | whole page | the page alone | 86 | 80 | 97 (93-100) | 0.92 |
| json | whole page | + document title | 85 | 79 | 98 (94-100) | 0.91 |
| json | whole page | + title + likely questions | 84 | 78 | 99 (96-100) | 0.91 |
| json | pieces | the page alone | 78 | 72 | 93 (87-98) | 0.86 |
| json | pieces | + document title | 79 | 72 | 95 (89-100) | 0.87 |
| json | pieces | + title + likely questions | 82 | 76 | 96 (91-100) | 0.90 |
| md+el | whole page | the page alone | 84 | 78 | 98 (95-100) | 0.90 |
| md+el | whole page | + document title | 86 | 80 | 97 (93-100) | 0.92 |
| md+el | whole page | + title + likely questions | 85 | 79 | 98 (95-100) | 0.92 |
| md+el | pieces | the page alone | 80 | 74 | 97 (93-100) | 0.88 |
| md+el | pieces | + document title | 80 | 74 | 97 (93-100) | 0.89 |
| md+el | pieces | + title + likely questions | 81 | 75 | 99 (96-100) | 0.90 |

### Hindi questions over English pages (19 questions)

| way | right page first | recall@3 | MRR |
|---|---|---|---|
| Hindi question as typed | 0 | 16 | 0.08 |
| Hindi question as typed, Hindi search words by Patram in the index | 26 | 37 | 0.35 |
| question translated to English by Patram | 84 | 89 | 0.88 |

### Which version of a circular

| way | questions | n | right page first | recall@3 |
|---|---|---|---|---|
| best index | amended circular | 14 | 29 | 93 |
| best index | all | 80 | 86 | 97 |
| best index + current version | amended circular | 14 | 93 | 100 |
| best index + current version | all | 80 | 94 | 94 |

### Answers: per cent, with 95% intervals over documents (80 questions with an answer, 20 without)

| system | right answer | right answer and right page | right page when answered | right 'not found' | wrong or made-up answer given (all) | all questions right | seconds a question |
|---|---|---|---|---|---|---|---|
| A. OCR text | 54 (38-70) | 52 (36-69) | 93 | 90 (75-100) | 27 (17-36) | 61 (48-75) | 0.5 |
| B. Patram Markdown text | 72 (60-84) | 70 (57-82) | 88 | 85 (68-100) | 21 (12-30) | 75 (65-85) | 0.5 |
| C. Patram HTML text | 59 (42-74) | 59 (42-74) | 89 | 90 (75-100) | 20 (13-28) | 65 (52-79) | 0.4 |
| D. Patram JSON text | 75 (66-82) | 72 (62-81) | 92 | 90 (75-100) | 16 (11-21) | 78 (71-84) | 0.4 |
| E. Patram Markdown + elements text | 78 (69-86) | 74 (63-84) | 91 | 85 (68-100) | 17 (11-23) | 79 (71-87) | 0.4 |
| F. Patram looks at 3 pages at once | 66 (57-74) | 62 (53-71) | 87 | 90 (75-100) | 24 (18-31) | 71 (64-78) | 4.1 |
| G. Patram looks at one page after the other | 65 (55-73) | 65 (55-73) | 87 | 95 (83-100) | 24 (17-31) | 71 (63-79) | 2.2 |
| H. E + current version | 78 (65-89) | 78 (65-89) | 99 | 85 (68-100) | 14 (7-21) | 79 (69-88) | 0.4 |
| I. H + small steps, sums by code | 80 (68-90) | 80 (68-90) | 100 | 85 (68-100) | 13 (7-19) | 81 (71-90) | 0.5 |
| J. I + checks in code | 79 (67-89) | 79 (67-89) | 100 | 85 (68-100) | 11 (5-17) | 80 (70-89) | 0.5 |
| K. J + Patram looks at the cited page | 72 (60-84) | 72 (60-84) | 100 | 95 (83-100) | 6 (2-11) | 77 (67-87) | 1.1 |

### Right answers by type of question (Hindi questions are also counted in their type)

| system | text | table | chart | two pages | amended circular | not in the library | Hindi |
|---|---|---|---|---|---|---|---|
| A. OCR text | 16/19 | 15/25 | 1/12 | 2/10 | 9/14 | 18/20 | 11/22 |
| B. Patram Markdown text | 17/19 | 21/25 | 7/12 | 4/10 | 9/14 | 17/20 | 13/22 |
| C. Patram HTML text | 17/19 | 20/25 | 0/12 | 3/10 | 7/14 | 18/20 | 13/22 |
| D. Patram JSON text | 18/19 | 19/25 | 10/12 | 3/10 | 10/14 | 18/20 | 14/22 |
| E. Patram Markdown + elements text | 17/19 | 22/25 | 9/12 | 4/10 | 10/14 | 17/20 | 15/22 |
| F. Patram looks at 3 pages at once | 17/19 | 18/25 | 9/12 | 0/10 | 9/14 | 18/20 | 14/22 |
| G. Patram looks at one page after the other | 18/19 | 20/25 | 9/12 | 0/10 | 5/14 | 19/20 | 15/22 |
| H. E + current version | 17/19 | 21/25 | 9/12 | 3/10 | 12/14 | 17/20 | 16/22 |
| I. H + small steps, sums by code | 16/19 | 21/25 | 9/12 | 6/10 | 12/14 | 17/20 | 16/22 |
| J. I + checks in code | 16/19 | 21/25 | 9/12 | 5/10 | 12/14 | 17/20 | 16/22 |
| K. J + Patram looks at the cited page | 15/19 | 19/25 | 8/12 | 4/10 | 12/14 | 19/20 | 14/22 |

### Paired differences between systems (points, 95% interval)

| from → to | measure | difference | interval |
|---|---|---|---|
| A → B | all right | +14 | +3 to +24 |
| A → B | silent errors | -6 | -15 to +3 |
| B → C | all right | -10 | -20 to +0 |
| B → C | silent errors | -1 | -11 to +8 |
| B → D | all right | +3 | -5 to +12 |
| B → D | silent errors | -5 | -14 to +3 |
| B → E | all right | +4 | -3 to +13 |
| B → E | silent errors | -4 | -13 to +3 |
| E → F | all right | -8 | -13 to -2 |
| E → F | silent errors | +7 | +1 to +12 |
| E → G | all right | -8 | -15 to +0 |
| E → G | silent errors | +7 | -1 to +14 |
| E → H | all right | +0 | -6 to +6 |
| E → H | silent errors | -3 | -7 to +1 |
| H → I | all right | +2 | -2 to +6 |
| H → I | silent errors | -1 | -4 to +2 |
| I → J | all right | -1 | -3 to +0 |
| I → J | silent errors | -2 | -5 to +0 |
| J → K | all right | -3 | -9 to +2 |
| J → K | silent errors | -5 | -10 to -1 |
| A → J | all right | +19 | +6 to +31 |
| A → J | silent errors | -16 | -24 to -8 |
| A → K | all right | +16 | +6 to +27 |
| A → K | silent errors | -21 | -30 to -11 |
