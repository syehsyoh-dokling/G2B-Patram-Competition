### Open weights on the GPU against the hosted API

| task | n | same to the letter | in content | seconds (median, GPU) |
|---|---|---|---|---|
| pages read to Markdown | 10 | 9 | 96.3% of the words and 92.7% of the numbers in common | 18 |
| answers from text | 30 | 18 | 24 of 30 answers the same | 4 |

### Finding the page

| way | questions | n | right page first (%) | right page in the first 3 (%) | MRR |
|---|---|---|---|---|---|
| Param 2 Embedding, question as typed | English, main test | 61 | 89 | 98 | 0.93 |
| Param 2 Embedding, question as typed | Hindi, main test | 19 | 79 | 89 | 0.87 |
| Param 2 Embedding, question as typed | Hindi, 40 new | 37 | 84 | 97 | 0.91 |
| word search (BM25), Hindi translated by Patram | English, main test | 61 | 87 | 99 | 0.93 |
| word search (BM25), Hindi translated by Patram | Hindi, main test | 19 | 84 | 89 | 0.88 |
| word search (BM25), Hindi translated by Patram | Hindi, 40 new | 37 | 57 | 76 | 0.68 |
| word search (BM25), Hindi translated by opus-mt | Hindi, main test | 19 | 68 | 89 | 0.79 |
| word search (BM25), Hindi translated by opus-mt | Hindi, 40 new | 37 | 57 | 78 | 0.67 |
