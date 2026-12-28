# The workflow in the BharatGen Playground: GO, HOLD and PERSON

Three trucks of the pack, step by step. All companies, papers and trucks are invented; the papers are drawn by a program. How to use the application: [`WALKTHROUGH.md`](../../WALKTHROUGH.md).

## Start

1. Open the [Playground](https://playground.bharatgen.com/), **Build your own workflow**, press **Import...** and choose [`workflow7.json`](workflow7.json).
2. At "Papers of one truck" press **Add files** and add `pack_01.pdf` to `pack_07.pdf` from [`pack/pdf`](pack/pdf). Press **Run it on 7 files**.
3. Wait for a minute after it has finished, then do the same with `pack_08.pdf` to `pack_14.pdf`, and with `pack_15.pdf`. The limit is 100 looks a minute, and 7 trucks need 91. If it says "busy", wait a minute and run that truck again.

A truck costs 65 credits, the whole pack 975. A new account has 1,000.

The Playground words the three answers in its own way:

| Our word | In the column "Decision" | Who acts |
|---|---|---|
| GO | Passes every check | nobody, the truck may leave |
| HOLD | Does not pass | the dispatch clerk has the papers corrected |
| PERSON | Marked for human review | the supervisor looks at the value that is named |

## GO: `pack_02`, the last valid day

The truck leaves on the last day of its e-way bill. A careless check would stop it. All three papers name TS33HC1180, the invoice SYN/26-27/6105 and the same value, and the last valid day still counts. **Passes every check.**

## HOLD: `pack_06`, one digit

Above the e-way bill, below the lorry receipt of the same truck:

![KA34 HF 9196 on the e-way bill, KA34 HF 9190 on the lorry receipt](../../docs/walkthrough/pack_06.png)

| | First look | Second look | Third look |
|---|---|---|---|
| E-way bill | KA34HF9196 | KA34HF9196 | KA34 HF 9196 |
| Lorry receipt | KA34HF9190 | KA34HF9190 | KA34 HF 9190 |

All looks agree, so this is not a misread: the papers contradict each other. **Does not pass**, with the reason "Same vehicle on e-way bill and lorry receipt". Patram, asked to decide alone, said GO.

## PERSON: `pack_12`, a number changed by hand

![RJ09 CD 9406 is struck out, RJ09CD4406 is written beside it](../../docs/walkthrough/pack_12.png)

Patram reads the handwritten RJ09CD4406 every time. The e-way bill says RJ09CD9406. The workflow does not call it a contradiction, because it cannot know who changed the number and why.
**Marked for human review**, with the reason "A value on the lorry receipt is struck out, smudged or covered". Patram alone said GO.

## One that an older version got wrong: `pack_01`

These papers are clean, and the truck passes. With `workflow4.json` it went to a person in the Playground, because Patram did not read all 12 digits of the e-way bill number on the lorry receipt. Since then the workflow asks for that number once more by itself.
Needless looks still happen, mostly with a form that is new to the workflow: 5 of 24 clean trucks in the test of 60 trucks in other layouts. No problem truck of that test was let go. The table of all 15 trucks is in the [README of the pack](pack/README.md).
