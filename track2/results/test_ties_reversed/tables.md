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
| ocr | whole page | the page alone | 86 | 80 | 97 (93-100) | 0.92 |
| ocr | whole page | + document title | 86 | 80 | 98 (94-100) | 0.92 |
| ocr | pieces | the page alone | 79 | 73 | 97 (93-100) | 0.88 |
| ocr | pieces | + document title | 85 | 79 | 98 (94-100) | 0.91 |
| md | whole page | the page alone | 85 | 79 | 97 (93-100) | 0.92 |
| md | whole page | + document title | 84 | 78 | 98 (94-100) | 0.91 |
| md | whole page | + title + likely questions | 82 | 76 | 99 (96-100) | 0.91 |
| md | pieces | the page alone | 85 | 79 | 99 (96-100) | 0.91 |
| md | pieces | + document title | 84 | 78 | 96 (91-100) | 0.91 |
| md | pieces | + title + likely questions | 85 | 79 | 98 (94-100) | 0.92 |
| html | whole page | the page alone | 86 | 80 | 96 (92-99) | 0.92 |
| html | whole page | + document title | 82 | 76 | 96 (92-100) | 0.90 |
| html | whole page | + title + likely questions | 82 | 76 | 99 (96-100) | 0.91 |
| html | pieces | the page alone | 78 | 72 | 98 (94-100) | 0.87 |
| html | pieces | + document title | 78 | 71 | 94 (88-99) | 0.86 |
| html | pieces | + title + likely questions | 85 | 79 | 98 (94-100) | 0.92 |
| json | whole page | the page alone | 88 | 81 | 97 (93-100) | 0.92 |
| json | whole page | + document title | 89 | 82 | 98 (94-100) | 0.93 |
| json | whole page | + title + likely questions | 85 | 79 | 99 (96-100) | 0.92 |
| json | pieces | the page alone | 80 | 74 | 96 (92-99) | 0.88 |
| json | pieces | + document title | 81 | 75 | 96 (92-100) | 0.89 |
| json | pieces | + title + likely questions | 81 | 75 | 98 (94-100) | 0.89 |
| md+el | whole page | the page alone | 86 | 80 | 98 (95-100) | 0.92 |
| md+el | whole page | + document title | 88 | 81 | 97 (93-100) | 0.93 |
| md+el | whole page | + title + likely questions | 85 | 79 | 98 (95-100) | 0.92 |
| md+el | pieces | the page alone | 88 | 81 | 97 (93-100) | 0.92 |
| md+el | pieces | + document title | 81 | 75 | 96 (90-100) | 0.89 |
| md+el | pieces | + title + likely questions | 84 | 78 | 98 (94-100) | 0.91 |

### Hindi questions over English pages (19 questions)

| way | right page first | recall@3 | MRR |
|---|---|---|---|
| Hindi question as typed | 0 | 16 | 0.08 |
| Hindi question as typed, Hindi search words by Patram in the index | 26 | 37 | 0.35 |
| question translated to English by Patram | 84 | 89 | 0.88 |

### Which version of a circular

| way | questions | n | right page first | recall@3 |
|---|---|---|---|---|
| best index | amended circular | 14 | 36 | 93 |
| best index | all | 80 | 88 | 97 |
| best index + current version | amended circular | 14 | 93 | 100 |
| best index + current version | all | 80 | 94 | 94 |

### Answers: per cent, with 95% intervals over documents (80 questions with an answer, 20 without)

| system | right answer | right answer and right page | right page when answered | right 'not found' | wrong or made-up answer given (all) | all questions right | seconds a question |
|---|---|---|---|---|---|---|---|
| A. OCR text | 56 (41-72) | 55 (39-71) | 96 | 90 (75-100) | 25 (16-34) | 63 (50-77) | 0.5 |
| B. Patram Markdown text | 71 (59-83) | 70 (57-82) | 89 | 85 (68-100) | 22 (13-31) | 74 (64-85) | 0.5 |
| C. Patram HTML text | 60 (43-75) | 60 (43-75) | 89 | 90 (75-100) | 19 (12-27) | 66 (53-80) | 0.4 |
| D. Patram JSON text | 76 (67-84) | 75 (65-83) | 95 | 90 (75-100) | 15 (10-20) | 79 (72-85) | 0.4 |
| E. Patram Markdown + elements text | 76 (67-85) | 74 (63-84) | 92 | 85 (68-100) | 18 (11-25) | 78 (70-86) | 0.4 |
| F. Patram looks at 3 pages at once | 65 (56-73) | 62 (53-71) | 87 | 90 (75-100) | 25 (18-32) | 70 (62-78) | 3.7 |
| G. Patram looks at one page after the other | 66 (57-74) | 66 (57-74) | 88 | 95 (83-100) | 23 (16-30) | 72 (64-80) | 2.2 |
| H. E + current version | 78 (65-89) | 78 (65-89) | 99 | 85 (68-100) | 14 (7-21) | 79 (69-88) | 0.4 |
| I. H + small steps, sums by code | 80 (68-90) | 80 (68-90) | 100 | 85 (68-100) | 13 (7-19) | 81 (71-90) | 0.5 |
| J. I + checks in code | 79 (67-89) | 79 (67-89) | 100 | 85 (68-100) | 11 (5-17) | 80 (70-89) | 0.5 |
| K. J + Patram looks at the cited page | 72 (60-84) | 72 (60-84) | 100 | 95 (83-100) | 6 (2-11) | 77 (67-87) | 1.1 |

### Right answers by type of question (Hindi questions are also counted in their type)

| system | text | table | chart | two pages | amended circular | not in the library | Hindi |
|---|---|---|---|---|---|---|---|
| A. OCR text | 16/19 | 16/25 | 1/12 | 2/10 | 10/14 | 18/20 | 12/22 |
| B. Patram Markdown text | 17/19 | 21/25 | 7/12 | 4/10 | 8/14 | 17/20 | 13/22 |
| C. Patram HTML text | 17/19 | 20/25 | 0/12 | 3/10 | 8/14 | 18/20 | 13/22 |
| D. Patram JSON text | 18/19 | 19/25 | 10/12 | 3/10 | 11/14 | 18/20 | 14/22 |
| E. Patram Markdown + elements text | 17/19 | 22/25 | 9/12 | 4/10 | 9/14 | 17/20 | 15/22 |
| F. Patram looks at 3 pages at once | 17/19 | 18/25 | 9/12 | 0/10 | 8/14 | 18/20 | 14/22 |
| G. Patram looks at one page after the other | 18/19 | 20/25 | 9/12 | 0/10 | 6/14 | 19/20 | 15/22 |
| H. E + current version | 17/19 | 21/25 | 9/12 | 3/10 | 12/14 | 17/20 | 16/22 |
| I. H + small steps, sums by code | 16/19 | 21/25 | 9/12 | 6/10 | 12/14 | 17/20 | 16/22 |
| J. I + checks in code | 16/19 | 21/25 | 9/12 | 5/10 | 12/14 | 17/20 | 16/22 |
| K. J + Patram looks at the cited page | 15/19 | 19/25 | 8/12 | 4/10 | 12/14 | 19/20 | 14/22 |

### Paired differences between systems (points, 95% interval)

| from → to | measure | difference | interval |
|---|---|---|---|
| A → B | all right | +11 | +0 to +21 |
| A → B | silent errors | -3 | -12 to +6 |
| B → C | all right | -8 | -19 to +2 |
| B → C | silent errors | -3 | -13 to +6 |
| B → D | all right | +5 | -4 to +15 |
| B → D | silent errors | -7 | -17 to +2 |
| B → E | all right | +4 | -3 to +13 |
| B → E | silent errors | -4 | -13 to +3 |
| E → F | all right | -8 | -13 to -2 |
| E → F | silent errors | +7 | +1 to +12 |
| E → G | all right | -6 | -13 to +2 |
| E → G | silent errors | +5 | -2 to +11 |
| E → H | all right | +1 | -6 to +7 |
| E → H | silent errors | -4 | -9 to +1 |
| H → I | all right | +2 | -2 to +6 |
| H → I | silent errors | -1 | -4 to +2 |
| I → J | all right | -1 | -3 to +0 |
| I → J | silent errors | -2 | -5 to +0 |
| J → K | all right | -3 | -9 to +2 |
| J → K | silent errors | -5 | -10 to -1 |
| A → J | all right | +17 | +5 to +29 |
| A → J | silent errors | -14 | -20 to -6 |
| A → K | all right | +14 | +5 to +24 |
| A → K | silent errors | -19 | -27 to -10 |
