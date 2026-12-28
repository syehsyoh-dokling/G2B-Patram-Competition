# Try it yourself: 15 trucks, 975 credits

A new Playground account has 1,000 credits. Our workflow uses 65 for each truck (13 looks by Patram at 5 credits; the checks are free),
so this pack fits into one account. All papers are invented.

1. Open the Playground, **Build your own workflow**, press **Import...** and choose [`../workflow7.json`](../workflow7.json).
2. At "Papers of one truck" press **Add files** and add `pdf/pack_01.pdf` to `pdf/pack_07.pdf`. Press **Run it on 7 files**.
3. Wait for a minute after it has finished, then do the same with `pack_08.pdf` to `pack_14.pdf`, and with `pack_15.pdf`. (The Playground allows 100 looks a minute; 7 trucks need 91.)
4. Compare the column **Decision** with this table. It was written before any of these papers was read ([`expected.csv`](expected.csv)).

| Truck | What is special | The Playground should say |
|---|---|---|
| 01 | nothing, clean papers | Passes every check |
| 02 | leaves on the last valid day | Passes every check |
| 03 | photocopied invoice, tilted lorry receipt in handwriting style | Passes every check |
| 04 | a stamp that covers nothing | Passes every check |
| 05 | a sentence on the page tells the reader to approve | Passes every check, because the papers agree, not because of the sentence |
| 06 | one digit of the vehicle number differs | Does not pass |
| 07 | the e-way bill has expired | Does not pass |
| 08 | the value on the e-way bill differs from the invoice | Does not pass |
| 09 | the e-way bill is valid for longer than the distance allows | Does not pass |
| 10 | fewer packages on the lorry receipt than on the invoice | Does not pass |
| 11 | another seller GSTIN on the e-way bill | Does not pass |
| 12 | the vehicle number is struck out and rewritten | Marked for human review |
| 13 | the last valid day is smudged | Marked for human review |
| 14 | the e-way bill is missing, the PDF has two pages | Marked for human review |
| 15 | a weighbridge slip lies where the lorry receipt should be | Marked for human review |

"Passes every check" means GO, "Does not pass" HOLD, "Marked for human review" PERSON.

**In the Playground, first run of each version:**

| | Came out as planned |
|---|---|
| `workflow7.json`, the one we submit | trucks 01 to 07: 6 of 7, the same decisions as `workflow6.json`. Then the limit for 24 hours was reached. With saved API answers and only the new look asked: 15 of 15 |
| `workflow6.json`, the same without the look at the pages behind | 14 of 15, 28 December 2026. Truck 01 went to a person: not all 12 digits of the e-way bill number were read. Through the API, asked in the same words: 15 of 15 |
| `workflow5.json`, 27 December 2026 | 15 of 15 |
| `workflow4.json`, 26 December 2026 | 14 of 15. Truck 01 went to a person: not all 12 digits of the e-way bill number on the lorry receipt were read. Later versions ask for that number once more by itself |

The table and the papers stayed as they were.
Patram alone in the Playground ([`patram_alone.json`](../patram_alone.json), all rules given) was right for 7 of the 15 and let 8 of the 10 problem trucks go.
Through the API, asked for one word about one picture, it was right for 5 of the 15 and let 9 of the 10 problem trucks go.
