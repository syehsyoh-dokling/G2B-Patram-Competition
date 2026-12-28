# Walkthrough: one truck that may go, one on hold, one for a person

## Demo access & Testing

| | |
|---|---|
| **Live application** | **https://g2b.muwahid.org**, then the button **Demo only**. No account, no key, nothing to install |
| **Video** | *(link follows: the video is being uploaded)* |
| **Source code** | https://github.com/syehsyoh-dokling/G2B-Patram-Competition |
| **Test results** | the button **Test results (demo only): see here** on the first page, or System Settings → Accuracy Results |
| **Track 1 in the Playground** | import [`workflow6.json`](track1/dispatch/workflow6.json) and follow [this page](#part-1-the-workflow-in-the-bharatgen-playground) |

**G2B in one minute.** A wholesaler in India receives goods by truck and pays for them later. G2B follows one purchase under one number: the order or contract, the papers of the truck, the invoice, the books and the payment. Patram 1.5 reads the papers, the program
checks and calculates, and Patram words the result. What does not fit is stopped with its reason. What is not certain goes to a person.

**What you see in the demo.** You enter as a visitor of an invented company, Tapti Wholesale, on 18 December 2026. More than 100 purchases are there already: paid, waiting, held and refused.

**Five things to try, about five minutes:**

| | Open | Do | You should see |
|---|---|---|---|
| 1 | Truck Tracking → Gate Clearance | choose "Vehicle numbers differ", **Use sample** | the truck is held, and the two numbers stand side by side |
| 2 | Invoices & Payments → Invoice Verification | choose "Round-off too large", **Use sample** | the invoice is not accepted, with the amount that is wrong |
| 3 | System Settings → Upload Any Document | choose "All papers of a new vendor in one PDF", **Use sample** | one PDF becomes a vendor, a bank paper that waits for a person, and a price list in the archive |
| 4 | Live Archive → Ask Patram | press one of the prepared questions | an answer with the page it comes from |
| 5 | Reconciliation → Payment History | open a purchase | its way from the papers to the payment |

**Good to know**

- **Everybody shares the demo.** Papers may bring goods in only once, so "Papers agree" goes to a person if somebody used it before you. The data are renewed when the server restarts.
- **The demo replays Patram's answers** to the sample papers; they were saved when the hosted Patram read them. Everything after the answers runs live. Your own papers need Patram itself: `--mode hosted` with your key, or `--mode own` on your GPU.
- **All papers, companies, accounts and banks are invented**, and no real money moves.
- **"Your first login"** on the first page is for people whom a company has invited. A visitor does not need it.
- **Without the internet:** [How to use G2B](suite/WALKTHROUGH.md) starts the same program on your own computer and goes through every page.

Part 1 shows the workflow of Track 1, part 2 the same check inside the application G2B. All companies, papers and trucks are invented.

![The way of the papers](docs/flow.png)

## Part 1. The workflow in the BharatGen Playground

### Start

1. Open the [Playground](https://playground.bharatgen.com/), **Build your own workflow**, press **Import...** and choose [`track1/dispatch/workflow6.json`](track1/dispatch/workflow6.json).
2. At "Papers of one truck" press **Add files** and add `pack_01.pdf` to `pack_08.pdf` from [`track1/dispatch/pack/pdf`](track1/dispatch/pack/pdf). Press **Run it on 8 files**.
3. Wait for a minute after it has finished, then do the same with `pack_09.pdf` to `pack_15.pdf`. The limit is 100 looks a minute, and 8 trucks need 96.

A truck costs 60 credits, the whole pack 900. A new account has 1,000.

The Playground words the three answers in its own way:

| Our word | In the column "Decision" | Who acts |
|---|---|---|
| GO | Passes every check | nobody, the truck may leave |
| HOLD | Does not pass | the dispatch clerk has the papers corrected |
| PERSON | Marked for human review | the supervisor looks at the value that is named |

### GO: `pack_02`, the last valid day

The truck leaves on the last day of its e-way bill. A careless check would stop it. All three papers name TS33HC1180, the invoice SYN/26-27/6105 and the same value, and the last valid day still counts. **Passes every check.**

### HOLD: `pack_06`, one digit

Above the e-way bill, below the lorry receipt of the same truck:

![KA34 HF 9196 on the e-way bill, KA34 HF 9190 on the lorry receipt](docs/walkthrough/pack_06.png)

| | First look | Second look | Third look |
|---|---|---|---|
| E-way bill | KA34HF9196 | KA34HF9196 | KA34 HF 9196 |
| Lorry receipt | KA34HF9190 | KA34HF9190 | KA34 HF 9190 |

All looks agree, so this is not a misread: the papers contradict each other. **Does not pass**, with the reason "Same vehicle on e-way bill and lorry receipt". Patram, asked to decide alone, said GO.

### PERSON: `pack_12`, a number changed by hand

![RJ09 CD 9406 is struck out, RJ09CD4406 is written beside it](docs/walkthrough/pack_12.png)

Patram reads the handwritten RJ09CD4406 every time. The e-way bill says RJ09CD9406. The workflow does not call it a contradiction, because it cannot know who changed the number and why.
**Marked for human review**, with the reason "A value on the lorry receipt is struck out, smudged or covered". Patram alone said GO.

### One that an older version got wrong: `pack_01`

These papers are clean, and the truck passes. With `workflow4.json` it went to a person in the Playground, because Patram did not read all 12 digits of the e-way bill number on the lorry receipt. Since then the workflow asks for that number once more by itself.
Needless looks still happen, mostly with a form that is new to the workflow: 5 of 24 clean trucks in the test of 60 trucks in other layouts. No problem truck of that test was let go. The table of all 15 trucks is in the [README of the pack](track1/dispatch/pack/README.md).

## Part 2. The same check in the application

G2B stands on the side of the buyer. It adds the day of arrival, the number plate, a note in plain words and the steps up to the payment. No key, GPU or network connection is needed for this part:

```bash
pip install -r track2/requirements.txt -r track4/requirements.txt -r suite/requirements.txt
python suite/run.py --data suite/data/tour
```

Open http://127.0.0.1:8100, press **Enter the demo**, then **Check the mail now**. The demo day is 18 December 2026. (If another program uses the port, add `--port 8200`.)

### The papers come in

Open **Truck Tracking → Document Inbox**.

![Document Inbox: a circular, two invoices and the papers of a truck](docs/walkthrough/app_inbox.png)

Patram says what each page is, and rules sort the messages. The circular is no purchase paper, so a person decides. The papers of MH19DA2278 wait for their truck.

### GO

Open **Truck Tracking → Gate Clearance**, choose "With a picture of the truck" and press **Use sample**.

![GO: the three papers agree and the goods may be received](docs/walkthrough/app_go.png)

Every answer has the same three parts: what **Patram read**, what **the program worked out**, and the **answer** in words. The page says who wrote the answer.

### HOLD

On the same page choose "Another truck at the gate". The papers agree with each other, but another truck stands at the gate: one digit of the number plate differs.

![HOLD: the plate shows MH19DA2271, the papers are for MH19DA2278](docs/walkthrough/app_hold.png)

The note names both numbers. A person can still decide, but only with a reason, which is kept under the ID of the trip.

### PERSON

Choose "A value is covered".

![PERSON: a value on the lorry receipt is covered](docs/walkthrough/app_person.png)

Something on the lorry receipt was struck out and written again by hand. The values fit together, but a changed paper is not for a program to accept: a person looks at it and decides, with a reason. What Patram read for certain cannot be typed over. If a value is in doubt, only that field opens, and the rules run again.

### The day at one glance

![Dashboard: papers that came in, what needs you, what is on hold](docs/walkthrough/app_dashboard.png)

From here the truck with GO goes on: **Check its invoice**, **Add to the books**, **Prepare the payment**, **Approve and pay**, all under one ID. No real money moves; the payment ends in a sandbox.

**How to use G2B, from the first setting to a paid truck:** [`suite/WALKTHROUGH.md`](suite/WALKTHROUGH.md).

## What this page does not show

- The three papers in part 1 are drawn by a program, and so are the trucks in part 2.
- In part 2 Patram's answers were saved earlier. The rules, the calculation and the pages run live.
- The application asks the questions of the Playground workflow and works with its rules. Then it asks again for doubtful values, and for a number or day at a box with an unusual name. The results of both are in the [README](README.md).
