## Track 2, dev questions

### What each reading keeps of the page (71 pages, per cent of the printed words and numbers)

| reading | words | numbers | numbers on the 9 chart pages | numbers: clean print | numbers: scan | numbers: phone photo | numbers: messaging app | seconds a page |
|---|---|---|---|---|---|---|---|---|
| ocr | 98 | 98 | 85 | 95 | 100 | 100 | 100 | 2.0 |
| md | 99 | 98 | 83 | 96 | 100 | 100 | 98 | 3.2 |
| html | 94 | 93 | 41 | 86 | 100 | 100 | 91 | 6.5 |
| json | 99 | 100 | 98 | 99 | 100 | 100 | 100 | 5.0 |
| md+el | 100 | 100 | 100 | 100 | 100 | 100 | 100 | 5.8 |

### Finding the page (20 questions with an answer; Hindi questions translated by Patram)

| reading | index unit | text in the index | right page first | recall@1 | recall@3 (95% interval) | MRR |
|---|---|---|---|---|---|---|
| ocr | whole page | the page alone | 85 | 80 | 98 (93-100) | 0.93 |
| ocr | whole page | + document title | 90 | 85 | 100 (100-100) | 0.95 |
| ocr | pieces | the page alone | 75 | 70 | 95 (83-100) | 0.86 |
| ocr | pieces | + document title | 90 | 85 | 100 (100-100) | 0.95 |
| md | whole page | the page alone | 80 | 75 | 98 (93-100) | 0.90 |
| md | whole page | + document title | 90 | 85 | 100 (100-100) | 0.95 |
| md | whole page | + title + likely questions | 95 | 90 | 98 (93-100) | 0.97 |
| md | pieces | the page alone | 75 | 70 | 98 (93-100) | 0.88 |
| md | pieces | + document title | 90 | 85 | 98 (93-100) | 0.95 |
| md | pieces | + title + likely questions | 85 | 80 | 98 (93-100) | 0.93 |
| html | whole page | the page alone | 75 | 70 | 98 (93-100) | 0.88 |
| html | whole page | + document title | 90 | 85 | 100 (100-100) | 0.95 |
| html | whole page | + title + likely questions | 95 | 90 | 100 (100-100) | 0.97 |
| html | pieces | the page alone | 70 | 65 | 98 (93-100) | 0.85 |
| html | pieces | + document title | 95 | 90 | 98 (93-100) | 0.97 |
| html | pieces | + title + likely questions | 85 | 80 | 98 (93-100) | 0.93 |
| json | whole page | the page alone | 80 | 75 | 98 (93-100) | 0.90 |
| json | whole page | + document title | 90 | 85 | 100 (100-100) | 0.95 |
| json | whole page | + title + likely questions | 95 | 90 | 98 (93-100) | 0.97 |
| json | pieces | the page alone | 85 | 80 | 98 (93-100) | 0.93 |
| json | pieces | + document title | 90 | 85 | 100 (100-100) | 0.95 |
| json | pieces | + title + likely questions | 85 | 80 | 100 (100-100) | 0.93 |
| md+el | whole page | the page alone | 85 | 80 | 98 (93-100) | 0.93 |
| md+el | whole page | + document title | 90 | 85 | 100 (100-100) | 0.95 |
| md+el | whole page | + title + likely questions | 95 | 90 | 98 (93-100) | 0.97 |
| md+el | pieces | the page alone | 75 | 70 | 98 (93-100) | 0.88 |
| md+el | pieces | + document title | 90 | 85 | 98 (93-100) | 0.95 |
| md+el | pieces | + title + likely questions | 85 | 80 | 98 (93-100) | 0.93 |

### Hindi questions over English pages (3 questions)

| way | right page first | recall@3 | MRR |
|---|---|---|---|
| Hindi question as typed | 0 | 0 | 0.06 |
| Hindi question as typed, Hindi search words by Patram in the index | 33 | 33 | 0.33 |
| question translated to English by Patram | 100 | 100 | 1.00 |

### Which version of a circular

| way | questions | n | right page first | recall@3 |
|---|---|---|---|---|
| best index | amended circular | 3 | 33 | 100 |
| best index | all | 20 | 90 | 100 |
| best index + current version | amended circular | 3 | 100 | 100 |
| best index + current version | all | 20 | 100 | 100 |

### Answers: per cent, with 95% intervals over documents (20 questions with an answer, 5 without)

| system | right answer | right answer and right page | right page when answered | right 'not found' | wrong or made-up answer given (all) | all questions right | seconds a question |
|---|---|---|---|---|---|---|---|
| A. OCR text | 60 (40-90) | 55 (33-85) | 89 | 100 (100-100) | 24 (5-42) | 68 (51-94) | 0.5 |
| B. Patram Markdown text | 85 (62-100) | 85 (62-100) | 90 | 100 (100-100) | 12 (0-29) | 88 (71-100) | 0.5 |
| C. Patram HTML text | 70 (53-90) | 70 (53-90) | 94 | 100 (100-100) | 12 (0-26) | 76 (64-94) | 0.4 |
| D. Patram JSON text | 90 (79-100) | 90 (79-100) | 95 | 100 (100-100) | 4 (0-13) | 92 (84-100) | 0.5 |
| E. Patram Markdown + elements text | 85 (62-100) | 85 (62-100) | 90 | 100 (100-100) | 12 (0-29) | 88 (71-100) | 0.4 |
| F. Patram looks at 3 pages at once | 75 (53-100) | 70 (50-100) | 94 | 100 (100-100) | 8 (0-15) | 80 (62-100) | 2.7 |
| G. Patram looks at one page after the other | 75 (56-100) | 75 (56-100) | 89 | 100 (100-100) | 16 (0-30) | 80 (65-100) | 1.0 |
| H. E + current version | 95 (87-100) | 95 (87-100) | 100 | 100 (100-100) | 4 (0-11) | 96 (89-100) | 0.4 |
| I. H + small steps, sums by code | 95 (87-100) | 95 (87-100) | 100 | 100 (100-100) | 4 (0-11) | 96 (89-100) | 0.5 |
| J. I + checks in code | 95 (87-100) | 95 (87-100) | 100 | 100 (100-100) | 4 (0-11) | 96 (89-100) | 0.5 |
| K. J + Patram looks at the cited page | 95 (87-100) | 95 (87-100) | 100 | 100 (100-100) | 0 (0-0) | 96 (89-100) | 1.0 |

### Right answers by type of question (Hindi questions are also counted in their type)

| system | text | table | chart | two pages | amended circular | not in the library | Hindi |
|---|---|---|---|---|---|---|---|
| A. OCR text | 5/5 | 5/6 | 0/4 | 0/2 | 2/3 | 5/5 | 2/3 |
| B. Patram Markdown text | 5/5 | 6/6 | 4/4 | 1/2 | 1/3 | 5/5 | 3/3 |
| C. Patram HTML text | 5/5 | 6/6 | 1/4 | 0/2 | 2/3 | 5/5 | 2/3 |
| D. Patram JSON text | 5/5 | 6/6 | 3/4 | 2/2 | 2/3 | 5/5 | 2/3 |
| E. Patram Markdown + elements text | 5/5 | 6/6 | 4/4 | 1/2 | 1/3 | 5/5 | 3/3 |
| F. Patram looks at 3 pages at once | 5/5 | 5/6 | 2/4 | 0/2 | 3/3 | 5/5 | 2/3 |
| G. Patram looks at one page after the other | 5/5 | 6/6 | 3/4 | 0/2 | 1/3 | 5/5 | 3/3 |
| H. E + current version | 5/5 | 6/6 | 4/4 | 1/2 | 3/3 | 5/5 | 3/3 |
| I. H + small steps, sums by code | 5/5 | 6/6 | 4/4 | 1/2 | 3/3 | 5/5 | 3/3 |
| J. I + checks in code | 5/5 | 6/6 | 4/4 | 1/2 | 3/3 | 5/5 | 3/3 |
| K. J + Patram looks at the cited page | 5/5 | 6/6 | 4/4 | 1/2 | 3/3 | 5/5 | 3/3 |

### Paired differences between systems (points, 95% interval)

| from → to | measure | difference | interval |
|---|---|---|---|
| A → B | all right | +20 | -5 to +41 |
| A → B | silent errors | -12 | -36 to +9 |
| B → C | all right | -12 | -28 to +6 |
| B → C | silent errors | +0 | -12 to +10 |
| B → D | all right | +4 | -10 to +16 |
| B → D | silent errors | -8 | -17 to +0 |
| B → E | all right | +0 | +0 to +0 |
| B → E | silent errors | +0 | +0 to +0 |
| E → F | all right | -8 | -33 to +24 |
| E → F | silent errors | -4 | -24 to +10 |
| E → G | all right | -8 | -15 to +0 |
| E → G | silent errors | +4 | +0 to +11 |
| E → H | all right | +8 | +0 to +26 |
| E → H | silent errors | -8 | -26 to +0 |
| H → I | all right | +0 | +0 to +0 |
| H → I | silent errors | +0 | +0 to +0 |
| I → J | all right | +0 | +0 to +0 |
| I → J | silent errors | +0 | +0 to +0 |
| J → K | all right | +0 | +0 to +0 |
| J → K | silent errors | -4 | -11 to +0 |
| A → J | all right | +28 | +6 to +44 |
| A → J | silent errors | -20 | -41 to +0 |
| A → K | all right | +28 | +6 to +44 |
| A → K | silent errors | -24 | -42 to -5 |
