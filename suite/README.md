# G2B: the four tracks as one application

*Verify Prior to Pay*. Powered by Patram 1.5.

The application stands on the side of the buyer: a truck with goods arrives at the gate.

**One purchase, one ID, four steps:** **Gate**, the truck papers (Track 1); **Check**, the invoice (Track 3); **Books**, the purchase register (Track 4);
**Pay**, the approval of the payment. The **transport** of the goods is a second payment under the same ID. Beside them stands **Ask**, questions to your own documents (Track 2).

```text
papers  ->  go-ahead by mail  ->  truck arrives  ->  Gate  ->  Check  ->  Books  ->  Pay
                   Ask, at any step
```

- **Dashboard** shows the day: papers that came in, what needs you, what is on hold, open payments, and one box for each kind of work.
- **Purchase Report** lists every purchase with its ID, from the day its papers came in to the day it was paid.
- **A purchase** shows how far it is and the one thing to do now. You may start at any step: with the truck papers, with an invoice, or with a bill.
- **Every step has the same three parts:** what Patram read, what the program worked out, and the answer. The page says who wrote the answer.
- A person decides with a reason, confirms doubtful values of a bill, or sends corrected papers. All of it stays under the same ID.
- **Books** holds the register, the export and questions about it. A bill added there, or a question asked in the library, gets an ID as well.

Each track is a module that runs on its own: its own process, its own API, its own database. Modules never call each other.
The page joins them. It carries a paper from one module to the next and writes the link to **one table, `transactions`**.

```text
browser ── ui :8100 ─┬─ trucks       :8101  Track 1  invoice + e-way bill + lorry receipt -> GO / HOLD / PERSON, with a note and the repair
                     ├─ invoices     :8102  Track 3  GST invoice -> APPROVE / FLAG / REVIEW, a status for every field, and a checked answer
                     ├─ library      :8103  Track 2  question -> answer with its page, or "not in the library"
                     ├─ books        :8104  Track 4  bill -> purchase register, input tax credit, CSV and Tally files
                     ├─ ledger       :8112           bills, payments, sales, expenses in one table -> accounts, bank forms, tax forms
                     ├─ freight      :8113           lorry receipt + agreed price -> what the transport costs; its payment goes through payments too
                     ├─ billing      :8114           own price list + trip or goods -> a bill to the customer, and what the customer paid
                     ├─ orders       :8115           purchase order or contract -> does the delivery keep to it, and are the papers complete
                     ├─ payments     :8107           bill in the books -> READY / HOLD / PERSON, last day to pay, transfer in a sandbox (no real money)
                     │                 └─ bank :8108     stands in for a bank, or the sandbox of Airwallex
                     ├─ inbox        :8109           email, folder, phone -> what each page is, and for which step
                     ├─ camera       :8110           the camera at the gate: a vehicle drives in -> a picture, "truck or not", and its number
                     ├─ passes       :8111           papers in order before the drive -> a mail to the owner, the driver, the gate and the purchase desk
                     └─ transactions :8105           the table that joins them by ID, and the diary of each trip
trucks, invoices, library, books, ledger, payments, freight, billing, orders, inbox, camera, passes ── patram :8106 ── Patram 1.5 (saved answers, your own GPU, or the hosted API)
```

`patram` is not a business module. It is the shared way to the model: the only process with the key, one limit of calls per
minute for everybody, and saved answers. It speaks the OpenAI format, so a vLLM server can take its place.

## Start

```bash
pip install -r track2/requirements.txt -r track4/requirements.txt -r suite/requirements.txt
python suite/run.py                  # demo: saved answers for the sample papers; no key, no GPU, no network
python suite/run.py --mode own --server http://localhost:8000/v1     # Patram on your own GPU
python suite/run.py --mode hosted    # hosted Patram: pictures leave this computer, test papers only
```

How to use it, from the first login to a paid truck: [`WALKTHROUGH.md`](../WALKTHROUGH.md).

Open http://127.0.0.1:8100 (if another program uses these ports, add `--port 8200`) and press "Enter the demo". "Check the mail now" brings in four sample emails; start them under "Document Inbox".
Or open "Manual Gate Clearance", choose "Papers agree" and press "Use sample". When the goods may be received, "Check its invoice" hands page 1
to the invoice module, and "Add to the books" hands the approved invoice to the register. Then "Prepare the payment"
and approve it. All four steps share one ID.
"Vehicle numbers differ" shows a truck on hold with its possible repairs, "E-way bill ended on the way" the papers of the first sample one day later,
"Another truck at the gate" a number plate that is not the one on the papers, "Supplier GSTIN is not valid" a value to confirm, and "Asks for another bank account" ends with a payment on hold.

`track1/dispatch`, measured on its own, asks if the truck may leave the seller. Here the same rules check the same papers at the gate of the buyer.
`arrival.py` adds the day of arrival (a bill that ended on the way puts the truck on hold; an arrival before the dispatch goes to a person) and the words
for the buyer. The numbers of Track 1 are for the question of the seller; "The whole way, measured" below is for the question of the buyer.

One module alone: `python suite/run.py --only patram invoices` and use http://127.0.0.1:8102/v1/records.
On a server of your own, with https: [suite/deploy](deploy/README.md). `python suite/endpoints.py` asks every address of a running G2B once and names those that do not work.

With containers (not built or tested by us yet): `docker compose -f suite/compose.yml up`.

## Accounts, the place of the model, and papers by email

**Accounts.** The first page shows the company and the login. The demo has an account without a password; in the other modes the first start asks for a company and an account. Passwords are kept
as scrypt hashes, a session ends after 12 hours. That first account is root; it makes the others, see [One company, four kinds of account](#one-company-four-kinds-of-account). Scripts such as `flow_test.py` need the application started with `--no-login`.

**System Settings, AI Model.** Your own server, the hosted API, or the saved answers. "Use this" first tests the connection, then `run.py` starts the modules again with the new choice. Of a saved key only the
last four characters are shown, and only to root; it belongs to one address, and is not sent over plain http to another computer. A `--mode` in the start command counts more than an older choice.

**System Settings, Connections & Keys** (`static/keys.js`) shows every connection on one page and lets root replace each key. A new one is tried first: the model answers, the mailbox opens, the sandbox
bank accepts the login. If not, the old one stays. A saved password is never tried at another address. Keys of the bank written here stand in the data folder and count before the file of the start command.

**System Settings, Setup Checklist** lists what is done and what is still open.

**System Settings, Email Integration** (`mail_in.py`, `modules/inbox.py`; searching the same places: `outside.py`).

- *Email:* a mailbox is read over IMAP every few minutes (Gmail, Zoho, Yahoo, Microsoft 365, others). It is opened read-only: nothing is marked, moved or deleted. Only pictures and PDFs are taken; the text of a mail is never used.
- *Sorting:* Patram says what each page is; rules put the set together. One invoice, e-way bill and lorry receipt go to the gate, a single invoice to the invoice check, anything else to a person.
- *Starting:* a person presses "Start the check". Or switch on "Start by itself" for senders on your list; the UI server then starts them, also with no page open. Papers for the gate wait for their truck first (next section). A sender's address can be faked, so this only starts the checks.

`python suite/measure_kinds.py` scores the sorting question from saved answers: **119 of 120** new pages were named right (24 of each kind). One e-way bill was taken for an invoice; with its set incomplete, a person
would have to sort it. The question was tried on 28 other pages first (28 right).

**A real mailbox** was read on 25 December 2026: an Outlook account with 85 letters, opened read-only, 60 days back. The one letter with a paper was found (an invented invoice from Singapore in a PDF). Patram named it a tax
invoice, and the invoice check sent it to a person, because it is no Indian GST invoice and the values could not be read. Reading a second time brought nothing new. Outlook needs an app of your own at Microsoft (client ID, client secret, refresh token); the sign-in then renews itself.

Then one letter with the sample papers of truck 1 was sent from that mailbox to itself, with the sender on the list and "Start by itself" on. Patram named the three pages right, the check started without a person, and the
gate had its answer 9 seconds after the mailbox was read: GO for an arrival on 11 December 2026, HOLD for 18 December, because the e-way bill had ended. Then the waiting room was built, and the same letter was read again
with the truck there first (the sample recording, dated 25 December): the truck waited, the letter came in, both were joined without a person, and the gate said HOLD with the day of the camera as the day of arrival.

Not tested by us: the other mail services. They go through the same code. Passwords and tokens for them are stored unencrypted in the data folder of this computer.

## One trip, one ID: from the papers to the payment

A trip gets its ID when its papers are taken up, before the truck drives. Everything after that stands under this ID, in a diary with day and time ("What happened").

```text
papers: mail, folder or phone  ->  Patram reads, rules compare  ->  go-ahead by mail  ->  picture at the gate  ->  same truck?  ->  invoice check  ->  books  ->  payment
```

- **Document Inbox** from a mailbox, from a folder on this computer (one subfolder for each truck; nothing in it is moved or deleted), or from the G2B app. "Check before the drive" asks if the truck may leave; no day of arrival is needed.
- **Dispatch Approval** (`modules/passes.py`, `mail_out.py`). Under System Settings, "Email Integration", you list the truck owner, the driver, the gate guard, the purchase desk or anybody else, for all trucks or for one number, and the mail account that sends (Gmail, Zoho, Yahoo, Cloudflare, Amazon SES or another server).
  Each person gets a mail of their own. Patram writes the text; the program checks every number in it and adds the exact values below. Only the decision GO is mailed, once, never after the last day of the e-way bill and never after the truck has come.
  If the papers no longer pass (a person corrected them, or sent others), the same people get a withdrawal.
- **The truck at the gate.** Pictures come from the phone, from a folder with pictures taken when the gate opens, or out of a recording of the camera. The time is the one written in the picture, else in the name of the file, else the time of the file (the page says so).
  Patram reads the number plate, the program finds the trip, and the rules run again with the plate and the day of arrival; the papers are not read a second time. Two trips that fit, or a number that is one sign off, are left to a person.
- **Arrival Log** is the log of the gate: picture, day, time, number plate, source, result, invoice and trip, for the days you choose. Also as a table for Excel, on paper, and as a short report: the program counts, Patram writes.
- **No payment before the truck has come.** The server checks this itself when a payment is prepared and when it is released. The invoice may be checked and booked earlier.

**The app for Android** (`mobile/`, version 1.4, 54 kB, Android 10 or newer) photographs papers and sends them. It is offered on the first page. Start with `python suite/run.py --phone`, install the app from the address shown under
User Management, "Mobile Devices", and join it with a code that works once, for ten minutes. The code decides what the phone may do, and the server checks it on every call:

| Code for | The phone can |
|---|---|
| driver, truck owner or manager | send the three papers of a truck and pictures of trucks at the gate, and ask what was decided about one truck by typing its whole number |
| gate guard or purchase desk | the same, and see the decision on the newest trucks: GO, HOLD or a person is looking, valid until, arrived |
| business owner (shop) | photograph supplier bills, enter sales of the day and expenses, and see a short summary of the shop |

The app asks the server by itself, every 20 seconds after papers were sent or during a shift at the gate, else about every 15 minutes, and rings when a decision or an approval waits. The server cannot wake a sleeping phone at once, and approvals need the login of a person, which lasts 12 hours. A phone can be removed at any time. Only the UI server answers the network, and it then asks everybody for the login.
Without https the pictures travel unencrypted, so use your own Wi-Fi. `python mobile/build_apk.py` builds the app from its source.
For a quick look at home there is a start without codes, `--phone --phone-open`, and an app that opens at once, `python mobile/build_apk.py --test ADDRESS`. Anybody in the same network can then join, so never use it with real papers.

**Tested:** `tests/test_trips.py`, and one whole trip in `tests/test_suite.py` (saved answers of Patram, drawn papers and pictures). The mails went to a mail server inside the test. The network code of the app was run on a computer against a running server.
**Not tested by us:** the app on a real phone, a real gate, and the sending of the go-ahead by G2B itself through a real mail service (one go-ahead written by G2B was sent from a Gmail account outside the application on 26 December 2026).

## Accounts: one table, all statements

A shop bill comes in by mail, folder, phone or upload. For a small shop, tick "For a small shop" under System Settings, "Email Integration": bills then go to the purchase books. Patram reads, code checks, a person settles what is in doubt,
the picture is filed in the archive, and the bill becomes one entry in the table of the module `ledger`. Payments made in G2B are entered by themselves; sales, expenses, opening balances and stock counts are typed or uploaded as a table.
From that table come 15 statements for the business, the bank and the tax return, as CSV, Excel or on paper: see [Track 4](../track4/README.md). They are drafts. Nothing is filed, and no accountant has checked them yet.
**Tested:** `tests/test_accounts.py`, `track4/tests/test_ledger.py`, and one bill from a joined phone to the statements in `tests/test_suite.py`. The demo figures are invented.

## The waiting room: papers and truck wait for each other

In India the invoice and the e-way bill exist before the truck leaves, and the driver carries them. So the papers may be mailed days before the truck, minutes after it, or not at all. Nothing depends on the order:

| What comes first | What happens |
|---|---|
| the papers | they wait for their truck, until the last day of the e-way bill (7 days if none was read) |
| the truck | it waits at the gate for its papers; after 30 minutes the page marks it as late |
| both at once | they are joined as soon as both numbers are read |

`pairing.py` joins them by the **vehicle number**: Patram reads it from the e-way bill and the lorry receipt, twice each, and from the number plate. The questions are those of the gate, so nothing is asked twice.
The **day of arrival is the day of the camera**, not of the letter. Being joined decides nothing: the gate still compares everything.

- **By itself** only if the sender is on your list, "Start by itself" is on, every look gave the same number, and there is exactly one truck and one set of papers with it. Otherwise a person presses "Compare".
- **The same papers a second time** go to a person: one e-way bill, or one invoice of a supplier, lets one truck through. Papers that were held before may come again, corrected.
- **A person chooses** if two sets of papers name the same truck, or the same number came twice. One truck can bring the goods of several purchases. If one sign differs, the page says so and joins nothing.
- **No papers by mail?** "Add its papers" at the picture of the truck takes photos of what the driver carries. "Needs no papers" is for a truck that came for something else.
- **No gate camera?** Switch the waiting off under System Settings, "Email Integration". Then the day of the letter counts as the day of arrival, or a person sets it.

`python suite/measure_waiting.py` puts all trucks and papers of a test set there at the same time (saved answers, no key):

| | joined by itself, right | joined by itself, wrong | a person chooses | still waiting |
|---|---|---|---|---|
| 40 trucks, number read from the picture | 30 | **0** | 2 | 8 |
| 504 trucks, true number instead of a picture | 483 | **0** | 21 | 0 |

Of the 8 that wait, 4 had another truck at the gate than on the papers and 4 an unreadable number plate: they should wait. The last day of the e-way bill was read right for 519 of 544, never wrong, else left open.
Drawn papers and trucks, which we had used for other tests before. "Late" is a mark on the dashboard; no message is sent to anybody.

## The camera at the gate

`cctv.py` and `modules/camera.py`. Nobody has to press a button when a truck arrives:

```text
recording or live camera -> something large drives in and stands still -> the sharpest picture is kept with its time
                         -> Patram: truck, another vehicle, or none -> Patram reads the number plate -> the papers are compared with it at the gate
```

- **The engine** (OpenCV) compares each moment with the empty yard. A person is too small, a lamp that is switched changes everything at once: neither takes a picture. It does not know what a truck is.
- **Patram** sees one picture for each visit, not the film. Only a truck goes on. The same number at the same live camera within ten minutes counts as one visit.
- **Ways in:** a recording under "Gate Camera" (mp4, webm, avi, mkv, mov, ts, dav; for example exported from the app of an Imou camera), a live camera with an RTSP address, a folder (`gate_camera` in the data folder is connected from the first start), or a web address where the camera's cloud puts pictures (`suite/weblist.py`, looked at every four seconds, only read). `python suite/camera_cloud.py` is an example of such a cloud.

28 drawn films, day, night (infrared) and rain, two of them with two trucks. `python suite/measure_cctv.py` counts the saved results again, `python suite/make_cctv.py --test FILMS` draws the films:

| | |
|---|---|
| trucks photographed and recognised | 18 of 18 |
| number plate read for sure and right / for sure but wrong | 18 of 18 / 0 |
| films without a truck in which a truck was reported | 0 of 12 |

What this does not show: the films are drawings from one fixed camera angle, and the engine was corrected on these same films (it cut one picture too small, and a truck as grey as the road was missed until colours were compared).
The live way was tested with a stream from this computer, not with a real RTSP camera.

**Two recordings of real security cameras** (MEVA dataset, CC BY 4.0, five minutes each, United States) were run through the engine unchanged. A car and a bus that drove in and stopped were each photographed;
shown short parts of both, Patram said "another vehicle" for the car and for the bus, so neither was taken for a truck. The engine also took pictures that were not needed: the car a second time after it moved up a little, and three of a
smaller car with people around it. There is **no truck in them**, so finding a real truck and reading its plate is still untested.

 Trucks that queue bumper to bumper, and a camera that moves, are not handled well. Recordings are not fetched from the
cloud of a camera maker: export the film there, or connect the camera itself.

## The truck itself, and corrections by a person

**Picture of the truck.** A fourth picture at the gate shows the truck. Patram reads the number plate twice, in two ways (`plate.py`), and a third time if the two differ. It is never told
which number is expected. The program compares: another number than on the e-way bill or the lorry receipt puts the truck on **HOLD**; a plate that cannot be read goes to a
**person**. If the two papers differ, the truck shows which paper is wrong. Our pictures (`truck_photo.py`) are drawings with invented numbers, not photos.

**Correct the values.** Where a person has to look, the values in doubt can be completed. Those that were read for certain stay as they are printed. The rules then run again: a correction cannot pass papers that really differ.

**What cannot be changed,** on the page or through the API: values of papers that passed, a bill in the books, the amount, GSTIN and account of a payment that was made, a decision, a bill to a customer, a journal entry (it is
only taken back, with a reason), and the steps that G2B itself writes. `pages_test.py` fills every page and tries each of these on a running copy: [`pages/LOG.md`](pages/LOG.md).

The first values and what was changed stay in the record. With automatic payment on, a purchase that passes a step goes to the next one by itself.

## The whole way, measured

`flow_test.py` sends new trucks through the running application, from the picture of the truck to the answer of the bank. The 40 trucks were drawn and what must happen to each was
written down before any was read (`flow/FROZEN.txt`). Run once with the hosted Patram on 24 December 2026; the full log is [`flow/final/LOG.md`](flow/final/LOG.md), one line per truck in
`flow/final/log.csv`, every answer of the banks in `flow/final/bank.json`.

**Run again on 26 December 2026** with 40 other trucks, after Check, Books and Archive had changed (`flow/FROZEN_second.txt`, [`flow/second/LOG.md`](flow/second/LOG.md)): again 40 of 40 ended as they should, 0 of 18 problem purchases were paid, and 22 of 22 valid ones were
(18 automatically, 11 without a person at any step; 9 through the sandbox of Airwallex, 13 through our own). Three values were wrong and taken as sure: one bank code of a new supplier (`second_04`, a person confirms every new account), one GSTIN with a sign missing (`second_32`)
and one digit of a vehicle number (`second_33`, held at the gate). 2 purchases were stopped because the price had changed without a memo; the played person confirmed the price.
A practice run on 9 trucks before it found one fault in Books, now repaired: a bill could refuse "done" at the moment it was finished.
**A third run on 27 December 2026** with 40 other trucks (`flow/FROZEN_third.txt`, [`flow/third/LOG.md`](flow/third/LOG.md)) went on to the second payment, the transport. The goods first: again 40 of 40, 0 of 18 problem purchases paid, 22 of 22 valid ones paid
(18 automatically, 8 without a person at any step; 5 stopped because of a changed price). Then the program asked for the transport of every trip:

| Transport of the 40 trucks | |
|---|---|
| paid with the right amount to the right account, or not paid | 40 of 40 |
| paid although it must not be: held at the gate (12), sender had paid (3), asks for more than agreed (3), no agreed price (2), a lorry receipt that has a payment (1), the same papers again (1) | 0 of 22 |
| due and paid | 18 of 18 (sandbox of Airwallex 11, our own sandbox bank 7) |
| values read on the lorry receipt | 199 of 199; one more was covered on purpose, and the person was asked |

The transport of five of these trucks was paid although their goods were not: the invoice was wrong, but the truck company had done its work. Pay, journal and report held the same 22 + 18 payments (2,399,459.55 and 186,215.94 rupees), and Beancount found no difference in this journal.
Three values at the gate were wrong and taken as sure: a digit of the vehicle number and one of the e-way bill number of `third_33` (held at the gate), and a digit missing in the e-way bill number of `third_32`, whose goods were rightly paid. The transport step was tried on 9 other trucks first (`flow/dev3`).
Transport payments were not part of the first two runs. Afterwards a review of the code found that the journal kept only the newest 1,000 payments; this is repaired and tested with 1,205.
After the run one more was found by a test and repaired in the archive module: for a moment a new price memo could count as compared although the result was still the old one.

The first run in detail:

| 40 new trucks | |
|---|---|
| ended as it should: the right account and amount paid, or stopped at the right step | 40 of 40 |
| purchases with a problem that were paid | 0 of 18 |
| valid purchases paid | 22 of 22 (17 automatically; 10 without a person at any step) |
| number plate read (4 more under mud all went to a person) | 36 of 36 |
| values read at Gate / Check / Books / bank details | 837 of 838 / 448 of 448 / 312 of 312 / 49 of 50 |
| first decision, before a person: Gate / Check / Pay | 39 of 40 / 24 of 25 / 21 of 22 |
| payments that arrived: sandbox of Airwallex / our own sandbox bank | 9 of 9 / 13 of 13 |

What this does not show:

- **The person was played by the program**, which types what is really printed. 12 of the 22 paid purchases needed that. A real person can make mistakes.
- **Drawings, not photos.** All papers and trucks are drawn. A real plate at a real gate is harder; we have not measured it.
- 120 trucks are few: with 0 of 54 wrong payments in the three runs the true rate could still be as high as about 5%; for transport, with 0 of 22, about 13%. The larger test of the first step is in `track1/dispatch`.
- **Two values were wrong and taken as sure.** One digit of a vehicle number (`final_33`: held at the gate) and a doubled digit in an account number (`final_06`: held, because the
  account was not the saved one). For a new supplier there is no saved account to compare with, so the person must really ask the supplier.
- On 9 other trucks (`flow/dev`) the way of asking for the plate was changed once, before the 40.

After this run the login, the settings, the inbox and the camera were added. That changed three of the frozen files, `modules/ui.py`, `modules/patram_gate.py` and one sample question in `modules/library.py`, and the page; the files that read and decide are the same.
To repeat it with the model, start the application with `--no-login`.

```bash
python suite/flow_test.py --log final      # score the saved answers again, no key; also: --log second, --log third
python suite/flow_test.py --make final     # draw the 40 trucks again
```

### As one application, against the troubles the organisers name

On 27 December 2026 40 other purchases went through the whole application, each with one trouble from the pages of the hackathon: blurred, skewed and copied pages, phone photos, orders hidden on the page,
missing and wrong papers, values changed by hand, papers that do not agree, wrong sums, another bank account, the same invoice again. Log: [`whole/LOG.md`](whole/LOG.md).

- **38 of 40 ended right. 0 of 21 problem purchases were paid.** 17 of 19 good ones were paid, 15 of them without a person. The other two waited for a person: same supplier, day and amount as another invoice.
- **After a repair these two are paid too:** two bills that look alike count as two deliveries if each has its own truck, arrival and e-way bill (`whole/after.json`). The purchase with another bank account that had also waited there is now stopped by the account check itself.
- **Patram alone**, asked once with the same pages, said no to all 40, also with a second, clearer question. It would never pay a wrong invoice, and never a right one.
- **1,454 values read, none wrong.** The books gave the same figures as Beancount (50) and as our second calculation of the tax and bank forms (111).
- **Questions about these papers: 16 of 18 right, none wrong.** One question in Gujarati failed with an error. After the repair 12 new questions in Gujarati, Tamil, Bengali, Telugu and Kannada: only **7 right, 1 wrong answer shown, 4 not found**.
- **These five languages after a second repair: 20 of 20 new questions right, none wrong shown** (`whole/questions_languages3.json`, written and frozen before the first was asked). Patram now gets a small word list and the names of the companies with the question. The total, the packages, the vehicle and the last valid day of one invoice are no longer searched: they come from what the gate has checked.
- **Found on the way:** the archive read truck papers one after the other, too slow for 40 trucks. It now reads six at a time and leaves out the photos of trucks.
- One of the two purchases with another bank account was stopped earlier, as a possible copy. The account check stopped it after that repair.

```bash
python suite/whole_test.py --log              # score the saved answers again, no key
python suite/languages_test.py                # the questions in five more languages
python suite/whole_after.py                   # the three purchases after the repair
python suite/pages_test.py --url URL --check  # every page of a running copy: what must be refused, and what must be saved
python suite/scenarios/play.py                # 93 cases for all four tracks, payment and reports, with saved answers: about 3 minutes, no key
```

The 93 cases are for showing the application, not a test of accuracy: papers and expected results were corrected while they were built. [What each one does](scenarios/RESULTS.md).

## Transport: the second payment of a trip

The supplier is paid for the goods, the transport company for the drive. `haulage.py` and `modules/freight.py` work out the second one; the page is "Freight & Rates".

```text
lorry receipt (page 3 of the truck papers)  ->  Patram reads it twice  ->  agreed price of that day  ->  amount  ->  a person approves  ->  sandbox bank
```

- **Agreed prices** are for a trip or for a tonne, for a route or for any route, with a first and a last day. Type them, or let Patram read them from a contract in the archive or a file. It reads each page twice, and nothing counts before a person saves it. A price is never changed: end it and add the new one.
- **The amount:** the price that was in force on the day of arrival; the closer route goes before "any route", then the newer price. A price for a tonne is multiplied with the weight printed on the lorry receipt. If the contract names the route in another way (a town instead of a state), a person says which price counts.
- **HOLD** if the truck papers are on hold, the lorry receipt says that the sender paid the transport, the same receipt has a payment already, or the bill of the transport company asks for more or less than agreed (by more than one rupee; a person types its amount).
- **PERSON** if the papers wait for a decision, a value was read in two ways, or no agreed price fits.
- **Payment:** the same way as for goods (account check, last day to pay, sandbox bank), but always released by a person. The amount is worked out on the server and never taken from the page. A paid transport is entered in the accounts as an expense.

`python suite/measure_freight.py` scores saved answers on 60 lorry receipts and 12 price papers, drawn for this test (clean, blurred, skewed, photocopied, some handwritten). They were read once, and nothing was changed afterwards:

| | |
|---|---|
| right decision and amount | 58 of 60 |
| wrong payments: receipts that must not be paid, or a wrong amount | 0 of 60 |
| receipts in order, but left to a person (the route was read in two ways) | 2 of 36 |
| prices in 12 price papers read right | 36 of 36; company and days right on 10 of 12 papers |

The first look alone, with the same rules, was right on all 60, so the second look cost two answers here and caught no mistake. The papers are our own drawings, much like the samples. GST on transport (also when the buyer owes it) is not worked out: ask your accountant.
**Tested:** `tests/test_freight.py`, with the way from the contract to the paid transport.

## Upload Any Document: nobody types a profile

System Settings, Upload Any Document (`anything.py`, `static/anything.js`). A file goes in, and Patram says twice what each page is; a third look decides if the two differ. A PDF with several papers is divided.
Then Patram reads the company on it twice. Code enters what both looks read the same, or what only one of them saw, and checks the check digit of the GSTIN. Where it goes:

| Paper | It is entered here |
|---|---|
| GST or Udyam certificate, visiting card, vendor form | Vendor Directory; your Company Profile if the GSTIN or the whole name is yours; if the name is only alike, a person says who it is |
| Tax invoice, lorry receipt | Vendor Directory: the seller, or the transport company |
| Passbook, cancelled cheque | the photo goes to the vendor with exactly this name, else a person chooses; a person also confirms the account there |
| Purchase order, contract | POs & Contracts, where a person confirms it, and the vendor |
| Price list, circular, rule | the archive, for the price list in the folder of the vendor |

Only empty fields are filled; what a person entered stays. A value on which the two looks differ, such as a city or a phone number, is left out, and the page says which. A name or GSTIN that is not sure is not entered: the paper waits with a filled form.

Measured on papers we drew ourselves (certificates, cards, forms, cheques, invoices and more; some tilted, dark, blurred or small). The way of reading was fixed on a first set, `anything_cases/`: at its first reading 36 of 42 papers were entered right, 5 went to a person and 1 got a wrong
email address. After that, a second set with other companies and other damage was drawn and read once, `anything_check/`: **41 of 42 entered right, 1 to a person, 0 wrong.** Layouts are the same in both sets, and no real certificate was tried.

```
python suite/measure_anything.py                        # 41 of 42, from the saved answers, no key
python suite/measure_anything.py --set anything_cases   # the first set with the way of reading as it is now: 38 of 42, 4 to a person
```

## The purchase order: what every purchase is held against

`orders.py` holds the rules, `modules/orders.py` the module, `order_sheet.py` draws the PDF; the page is "POs & Contracts", with a tab that lists all of them.

- **It comes in as a file or is written here.** Patram reads a file twice, code compares the readings and asks a third time where they differ, and a person confirms the values. The form carries the fields of Indian purchase orders; no law prescribes their form.
- **It can come as the copy of a mail.** `modules/inbox.py` asks Patram a second question about every page that looks like an invoice or like something unknown: is this an order, a contract, an invoice? An order of a known sender is filed at once, others wait in the inbox. The sender of a mail can be faked, so a copied order counts only after a person confirmed it. The page also says if the mail did not go to an address of that vendor in the directory.
- **Another program can hand it over**, with a key made under System Settings, Document Upload:

  ```bash
  curl -X POST http://127.0.0.1:8100/api/purchase-orders -H "Authorization: Bearer YOUR_KEY" -F "files=@order.pdf" -F "kind=po"   # or kind=contract
  curl http://127.0.0.1:8100/api/purchase-orders/5 -H "Authorization: Bearer YOUR_KEY"                                         # its state, no prices
  ```
- **Every invoice is compared** with vendor, buyer, days, articles, unit prices, quantities and total. Deliveries of one order are added up. An order or contract can also be for one delivery only.
- **Asked papers must come.** A missing paper holds the payment, and no reason replaces it. A difference in price or quantity can be accepted by a person who may release payments, with a reason; if the numbers change, the question comes back.
- **The payment asks the server, not the page.** `ui.py` checks the order and every step again before a payment is created and before it is approved: the purchase stands in the books, no step is left out, the gate still says GO, and the truck has come. One purchase has one payment for its goods. An order without auto approve always waits for a person.
- **It goes to its own vendor only.** The rules compare GSTIN and name of the chosen vendor with the order before a mail is written.

**Measured:** 40 new drawn orders and contracts in four layouts (clean, blurred, skewed, photocopied, phone photo), read once after the rules were fixed; scored as read, before a person corrects anything:

| | |
|---|---|
| Values right | 1,148 of 1,169 (98%) |
| Wrong and not marked | 11 of 1,169; most are HSN codes and letters of an article name |
| Papers without any mistake | 30 of 40 |
| Invoices that break the order | 223 of 224 stopped. The one let go: the total of the order was not read, and the test did not work it out from the lines, as the application does |
| Invoices that keep to the order | 35 of 39 not stopped; the 4 stopped ones come from a GSTIN or an article read wrong |

One paper could not be used as read, because its number was missing. `python suite/measure_orders.py` repeats this from saved answers. The papers are invented.

**Is it an order at all?** The two questions of the inbox found all 40 of these orders and contracts, and took none of 60 other tax invoices and 14 circular pages for one (`python suite/measure_order_mail.py`).

**Tested:** `tests/test_orders.py`, `tests/test_desk.py` (the copied mail), and part 2 of the walkthrough. A real mail to a vendor, with an Outlook mailbox in the copy, was taken in and recognised as a purchase order on 28 December 2026. That is one mail, not a measurement.

## One company, four kinds of account

A company may run trucks, sell goods and keep an office at the same time. Each part gets its own account, and one account stands above them:

```text
root                              sees and does everything, makes the accounts, one journal, cash of the whole company
 ├─ Truck company                 bills its customers for each trip or tonne, enters its costs
 ├─ Distributor and warehouse     buys (papers, checks, books, payments) and bills its customers by tonne or piece
 └─ Operations                    uploads income and expenses, keeps the running costs
```

- **Making an account:** root opens User Management, "Users & Roles", and gets a code to hand over. It works once, for 24 hours; the person sets the password. One account may have several parts. G2B sends no mail for this. The last root cannot be removed.
- **Rights are checked on the server** (`accounts.py`), at every request: what is not named there is for root only. A changed right counts at once. Approving and paying need the right "May release payments" as well.
- **Customer Billing** (`selling.py`, `modules/billing.py`): prices are typed or uploaded (Excel or CSV) and hold from a day to a day. A price for one customer goes before a price for all. For a trip, Patram reads the lorry receipt twice, and a value that differs is left empty. The program works out amount, GST and number. The same lorry receipt is not billed twice. A bill is never changed, only cancelled, and only before money came in.
- **Income and expenses as a table** (`sheets.py`): Excel or CSV. The page shows every row before anything is entered; a row that looks entered already is not ticked, and the same row of the same file is never entered twice.
- **One journal:** every entry carries its part. "Money of the company" shows cash and bank of each part and together, what customers owe and what suppliers wait for. The total must be the cash and bank accounts of the journal, and the page says so.
- **Where payments meet:** money to suppliers and transport companies leaves through "Pay" with its checks. An uploaded expense is money that has already left.

**Tested:** `tests/test_roles.py`, invented figures, and once by hand in the demo. **Not done:** matching a bank statement with open bills, reverse charge on transport, several companies in one installation, and a check by an accountant. The rights separate the work of people in one company; whoever controls the computer can read the data.

## Vendors, and the report of all purchases

**Vendor Directory** (`vendors.py`, on the module `payments`). One page for each supplier of goods and each transport company: its email addresses, its passbook or cancelled cheque, its bank account, and its contracts and price memos.
Patram reads the passbook twice and fills the form. The account counts only after a person has written down how it was checked. "Add them" puts the addresses on the list of known senders.

**Purchase Report** (`report.py`). One row for each purchase, from its papers to its payment. Each column comes from the module that did the step. **Finished** means that goods and transport are both paid. Filters: day, state, vendor, and any word (truck, invoice, ID, reference of the bank).
The transport stands beside the goods with its company, amount, day and bank reference.

**Payment History** (page under Reconciliation). Every payment that was prepared in Pay, the newest first: the day, the purchase, the company, the amount, the state and the bank reference. Choose **Truck service** or **Goods**, then one truck company or one supplier,
a state, a period or any word. Below the table stands what each company was paid. "Table for Excel" gives the rows you see.

**GST History** (page under Reconciliation, for the root account). GST month by month: tax on sales, new credit from bills, credit used, what is left to pay in cash, what was paid with a challan, and the credit that is left. Below it stands every bill and sale behind the sums,
with its state of credit: claimed, on hold, not allowed, or claimed although the bill was refused in Pay. The page adds both up and says if they agree. Income tax, and GST on the bills of truck companies, are not in it.

**Is the money the same everywhere?** Below the totals the page compares Pay, the journal and the report itself, payment by payment, for goods and for transport. A payment that is missing or has another amount is named.
On the saved data of the 40 trucks of 26 December 2026 all 22 payments (2,320,227.32 rupees) fit. Then we paid one transport in the local sandbox bank, and it stood in all three places; taken out of the journal on purpose, it was named (`tests/test_money.py` does the same with invented figures).

**A bill that a person refused in Pay** stays in the books, but "Bills to pay" lists it first with the reason, and the drafts of GSTR-3B and GSTR-9 say how much credit comes from such bills. The credit is not taken away: a wrong bank account does not make the tax on a bill wrong.

```bash
curl "http://127.0.0.1:8100/api/report?state=held"          # you, next, running, held, transport, done
curl "http://127.0.0.1:8100/api/report.csv?since=2026-12-01" # the same rows for Excel
curl "http://127.0.0.1:8100/api/report/payments?kind=freight"  # goods or freight; also party, state, since, until, q; payments.csv for Excel
curl "http://127.0.0.1:8100/api/ledger/v1/reports/gsthistory?period=2026-27"
```

(With accounts, both need the login of the page.)

## Pay


Patram reads the bank details on the bill twice. Rules in `payable.py` then decide, and Patram writes the note:

- **HOLD** if the bill asks for another account than the one saved for this supplier, if the same invoice was already approved, or if an earlier step did not pass. If the first account that a person confirms is not the one on the bill, the payment is held as well, until it is confirmed once more.
- **PERSON** for the first payment to a supplier, a doubtful reading, a missing GSTIN, or a purchase that skipped a step.
  Without a GSTIN only the name can be compared: the same name with the same invoice number, or with the same day and amount, is shown as a possible copy.
- **Automatic payment** counts for payments that are prepared after it was switched on, never for older ones.
- **Two people for a new account** is a switch under Payment Automation, off at the start. With it, whoever confirmed a new account cannot release the first payment to it.
- **READY** otherwise. A person approves. "Approve and pay" sends the order to a **sandbox bank** and shows its way until it arrives or comes back.
  "Approve only" gives a CSV with the payment details instead, to pay at your own bank and write its reference here.
- **Last day to pay:** 15 days after the goods arrived, or the days agreed in writing, at most 45, for a micro or small supplier (MSMED Act 2006, sections 2(b),
  15 and 16). Traders are not covered. We checked this in several commentaries, not in the official text; it is no legal advice.

**No real money moves.** `bank_client.py` accepts only sandboxes: the one of this application (`modules/bank.py`, offline, the default) and the test systems
of Airwallex (`api.sandbox.airwallex.com` and `api-demo.airwallex.com`; your own keys go on the page **Connections & Keys**, or into `AIRWALLEX_CLIENT_ID`, `AIRWALLEX_API_KEY` and `AIRWALLEX_BASE_URL`).
The live address is refused. With keys, the person or the rule for automatic payment picks the bank for each payment;
`--bank airwallex` makes it the first choice. "Answers of the bank" on the page, and `GET /api/payments/v1/records/{id}/bank-log`, show each answer word for word, with the
time, the HTTP status and the trace number of the bank. Details of the sandbox account's owner are left out. Airwallex keeps an INR transfer SCHEDULED for a while (seconds
to some minutes on 24 December 2026) and refuses to simulate the next step until then; after that it went to PROCESSING, SENT and PAID. It checks that the branch code exists,
so the invented IFSC of our samples is replaced there, and the page says so. An order gets its number before it is sent; after a lost answer the same number is looked up, so it is not paid twice.
In the sandbox bank an account ending in 0000 does not exist: use one to see a payment come back.

**Payment Automation** is off. Switch it on there, under "System Settings". A bill is then paid without a person only if it is READY, the bill itself shows the saved account, an
earlier payment to that account arrived, and it stays within the limits for one bill and one day. A new or changed account always waits for a person.

**Passbook or cancelled cheque.** Add a photo to a payment. Patram reads it twice, the second time larger and with more contrast. It is compared with the bill and the
saved account; it never confirms an account by itself, because the reading can be wrong:

| 30 invented pictures each | right | sent to a person | wrong, but taken as sure |
|---|---|---|---|
| `passbooks_check` (the test: drawn and asked once, after the way of reading was fixed) | 19 | 10 | 1 (a stamp over one digit) |
| `passbooks` (used to choose the way of reading) | 19 | 11 | 0 |

Three of the 30 hide most digits on purpose, so 27 can be read. `python suite/measure_passbooks.py` repeats the numbers from saved answers. Pictures of real passbooks on
the web show real people and their accounts; we only looked at their arrangement, and neither stored nor sent any.

This step is also part of "The whole way, measured". It is not one of the four tracks. The supplier with a saved account in the demo is invented.

## The table

| Column | Meaning |
|---|---|
| `txn_id` | `TX-000011`; rows with the same ID are one business transaction |
| `module`, `record_id` | which record of which module; a record belongs to one transaction only |
| `status`, `summary` | running, ok, person, stop or failed, and a short text for the list |
| `title`, `created`, `updated` | |

It stores no papers and no values from them. Those stay in the module that read them.

## API

Every call needs the cookie of a login (or `--no-login`). Through the UI server, writing calls need the header `x-suite: 1` (books: `x-bills: 1`), so another web page cannot make them.

| Call | What it does |
|---|---|
| `POST /api/trucks/v1/records`, `POST /api/invoices/v1/records` | upload `files`; returns 202 and a record number at once. Trucks also take `arrived` (YYYY-MM-DD, empty = today) |
| `GET /api/<module>/v1/records/{id}` | state (`queued`, `running`, `ready`, `failed`), outcome, reasons, every value |
| `POST /api/<module>/v1/records/{id}/decision` | a person decides, with a note; the module's own result stays as it was |
| `GET /api/trucks/v1/records/{id}/public` | what the circular and court rulings say about the mistake on these papers |
| `POST /api/library/v1/records` | `{"question": "..."}` |
| `POST /api/documents`, `GET /api/documents/{id}` | another program adds documents, with a key instead of a login |
| `POST /api/library/v1/places` | connect a folder or an address: `{"address": "...", "minutes": 15}` |
| `POST /api/payments/v1/records` | picture `files` and the values of the bill as JSON in `bill`; then `/account`, `/approve` (`pay`, `bank`), `/paid` or `/reject` |
| `POST /books/api/bills`, `GET /books/api/register` | see `track4/README.md` |
| `POST /books/api/ask` | `{"question": "..."}`: a calculation over the register, with its steps |
| `POST /books/api/bills/{id}/note` | message about a bill on hold; nothing is sent |
| `POST /api/trucks/v1/records/{id}/values`, `POST /api/invoices/v1/records/{id}/values` | the values as a person corrected them, `{"values": {...}, "note": "..."}`; the rules run again |
| `POST /api/payments/v1/auto` | automatic payment: `on`, `bank`, `limit`, `day_limit` |
| `POST /api/transactions/v1/transactions` | first record of a new transaction; returns the ID |
| `POST /api/transactions/v1/transactions/{txn_id}/links` | add a record of another module |
| `GET /api/waiting` | the waiting room: papers without their truck, trucks without their papers, and who belongs together |
| `GET /api/inbox/v1/items`, `POST /api/start/{id}` | papers that came in; make a purchase of one, with the picture `sighting` of the gate camera if there is one |
| `POST /api/camera/v1/films`, `GET /api/camera/v1/sightings` | look through a recording (`file`, `began`); what the camera saw |
| `POST /api/model`, `POST /api/model/test` | where Patram runs |
| `GET /api/health` | state of every module |

Trucks, invoices, library, camera and transactions describe themselves at `/api/<module>/openapi.json`.

## The archive

Track 1 files, Track 2 finds. The archive is one ordinary folder, `archive` in the data folder, and it can be read without G2B:

```
archive/
  Suppliers/Konkan Supplies 27ZZZFX4208G6ZD/
    Trips/2026-12/TX-000002 SYN_26-27_3017/    the papers as they came in, and small JSON files with what Patram read and what was decided
    Contracts/   Price memos/   Old papers/2025/
  General/Gate rules/   General/Freight/       any other folder; the names are free
```

The papers of a truck are filed by themselves as soon as they are checked. The folder is the only thing Tracks 1 and 2 share; no module calls the other. A file that a person moves to another folder is not read again.

**Find.** The page **Document Library** shows papers while you type: document, folder, page x of y, the words in question, the picture of the page and the original file. Every page is cut into chunks and kept in an SQLite index (FTS5, BM25).
`1,00,494.00` and `100494` are the same, `MH 19 DA 2278` finds `MH19DA2278`, डीज़ल finds डीजल, a typing mistake is corrected with the words the archive holds, and a search can stay inside one folder. No model is asked.

**Chunks** ([`chunks.py`](chunks.py)). A chunk is a stretch of the page's own text, never rewritten; its heading and the heads of its table are shown beside it. Cuts are made after a heading, a table row or a sentence (also at the Hindi danda `।`),
and in a very long sentence between two words: not inside a word or a Hindi letter with its signs, a number, a date, or an amount with its unit. Running text has up to 600 letters in a chunk, and neighbours may share a sentence. The search in office folders uses the same function.
[`measure_chunks.py`](measure_chunks.py) compares every chunk with the text of its page, by rules of its own:

| pages | chunks | not the text of the page | cut inside a word, number, amount or date | text lost | lines shown by the search that are the page's own text |
|---|---|---|---|---|---|
| 71 English | 608 | 0 | 0 | 0 | 1,147 of 1,147 |
| 4 dense Hindi | 14 | 0 | 0 | 0 | 33 of 33 |
| 23 Hindi memos | 75 | 0 | 0 | 0 | 439 of 439 |
| 22 of official circulars, mostly Hindi (not in the repository) | 322 | 0 | 0 | 0 | 293 of 293 |

Few of these pages have text long enough to be cut inside a paragraph, so the same pages were also cut every 120 letters: 303 cuts inside running text, none wrong. The rules were improved on these pages, so this is not a clean test.
"The text of the page" is what Patram read. Where we know the printed text, 85 of 91 such cuts have the same three words on both sides as the print; four of the other six lie in the description of a chart, which Patram words itself, and at two it read a Hindi word otherwise. On the four Hindi pages it read about 1% of the letters otherwise (बदलेगा as बढ़लेगा).

**Ask.** The same box asks Patram a question in English or Hindi. In an archive with more than 25 documents the quick search first picks the 25 that fit best; the method measured for Track 2 (system V: 54 of 66 new, hard questions right, 1 wrong answer shown) then answers from them. A question in English takes 1 to 5 seconds, one in Hindi about 13; a question about an amount, in a document with many rules, takes longer. If Patram is divided on whether a rule holds, no amount is given.

**Match.** Every invoice is compared with the contracts, price lists and memos of its supplier ([`matching.py`](matching.py)):

1. Patram reads the agreed prices on each paper twice, from the picture and from the text. Where the two differ it is asked once more. A price or a day counts only if it is printed on the page.
2. The rules choose the newest price in force on the day of the invoice and compare. They also find an invoice number that came in twice, an agreement that has ended, and a price that changed since the last invoice without a memo. What is not certain goes to a person.
3. Patram writes what does not fit. A program checks its numbers; if they are wrong, the plain sentence of the program is shown.

Both papers stand side by side on the page of the purchase. The payment is refused, on the page and at the server, until a corrected invoice comes or a person accepts this one with a reason. A new memo is also compared with older invoices.

**Limits.** Prices for one unit are compared, before tax; discounts, freight and quantity scales are not. An invoice that was not checked by the invoice check has no lines to compare, and one whose supplier has no price paper in the archive is not compared; the page then says nothing. If the archive does not answer, a payment with a checked invoice waits.

### What courts and offices say about a truck

If a truck is not GO, its page has a part "What courts and offices say" ([`rulings.py`](rulings.py)). For a wrong vehicle or invoice number, or an e-way bill without a vehicle number, it shows how many characters differ,
what the official circular 64/38/2018 says about that, and rulings of the Allahabad High Court about the same mistake, with a link to the page. It explains; it never changes GO, HOLD or PERSON, and it is no legal advice.

- **Sources.** Five rulings: four from the [open archive of Indian High Court judgments](https://registry.opendata.aws/indian-high-court-judgments/) (CC BY 4.0, no account), one from the site of LiveLaw. We looked through 1,636 of the 9,938 tax writs of this court that the archive lists for 2024 to 2026;
  9 are about e-way bills and section 129. We chose the five by hand; one of them kept the penalty. This does not show how often a penalty is cancelled.
- **Checked against outside.** `python suite/rulings.py --fetch` downloads each ruling from its public address and refuses a file that is not the same as ours to the byte. The PDFs are not in the repository.
- **Patram reads, code checks.** A value counts only if it is printed in the ruling. The first reading gave 28 of 30 values right, and one mistake was serious: a dismissed petition was read as "decide again". Now the result needs two of three: the first look, a second look at the end of the ruling, and the usual words of a court.
  After that change 30 of 30, on the same five rulings; the result was also right on three others.
- **Is this truck, GSTIN or e-way bill real?** The program cannot know. The government sites have no open door for programs and ask for a sign-in or a picture puzzle, which we do not get round. The page gives the person the value and the address. These sites did not answer from our place outside India, so we have not tried the links.
- **Asking the rulings in the archive** (button "Rules for trucks"): of 9 questions 5 were handled right (one of them has no answer there), 4 were answered "not found" although the ruling has the answer, mostly questions with "why". None was answered wrongly.

### News from outside about a truck number

On the page Document Library, "News about a truck", a person gives the link of a public report ([`news.py`](news.py)). G2B fetches the page, finds the truck numbers in it, and Patram says for each number what is reported. Every truck with the same number then gets a **note for a person** on its page and a line in its diary.
A person writes what they found; the note stays with the trip. It never changes GO, HOLD or PERSON: a copied number belongs to an honest truck too.

- **Patram reads, code checks.** Two looks with different questions have to agree; if they do not, the note says that a person has to read the report. The sentence shown has to stand on the page and name the number, else the program shows the line of the page itself. Only the same whole number counts.
- **Three real cases:** two trucks with the same number ([EastMojo, 2019](https://www.eastmojo.com/news/2019/09/04/assam-2-timber-laden-trucks-with-same-registration-number-seized/)), two vehicles with swapped plates ([The Tribune, 2025](https://www.tribuneindia.com/news/himachal/highway-heist-transport-officials-crack-code-of-overload-syndicate)),
  and a truck whose number stood wrongly on its e-way bill, where the court cancelled the order (Writ Tax 607 of 2025, one of the rulings above).
- **Tested on 26 December 2026** with hosted Patram: 3 of 3 numbers in the two reports read as we had written down before (`python suite/news.py --count`). Then drawn papers of five trucks went through the application (`suite/news_flow.py`): the three with a reported number got their note, one number that differed in the last digit and one that is named nowhere got none.
  In the first run the note about the court case said that the right number was the wrong one; we repaired the facts that Patram gets and ran it again. Two reports are few: this shows that it works, not how often it is right.
- **Limits.** There is no feed: a page is read because a person gave its link. Some sites refuse programs, and that is accepted. The text of a page is not kept; the note keeps the link and one sentence.

### Search in email, Google Drive and office folders

A price memo often never reaches the archive: it lies in a mailbox or on a shared drive. **Search email and drives too**, on the page Document Library, looks there ([`outside.py`](outside.py)). It also starts by itself when Patram finds no answer in the archive.

| Place | Where it is connected | What is searched |
|---|---|---|
| Email | the mailboxes of the "Document Inbox" (Gmail, Zoho, Yahoo, Microsoft 365, IMAP); nothing new to set up | by the mail server. Gmail also looks into attachments; other servers know the subject, the text of the mail and usually the file names |
| Google Drive | System Settings, Folders & Drives: your own Google OAuth client, then "Sign in with Google" | by Google, also the text of scans; the whole Drive, or one folder and up to 100 folders in it |
| Office folder | System Settings, Folders & Drives: a drive, `\\server\share`, or the folder of Google Drive for desktop. Folders connected for truck papers are searched too | an index on this computer: names, folders, and the text inside PDFs. A scan is found by its name only. At most 50,000 files |

Each hit shows the original, its page if the PDF has text, and whether the archive has it already (the same file, by its SHA-256). **Put into the archive** suggests a folder by the name or GSTIN of the supplier. Patram then reads the paper, the open question is asked again, and all invoices are compared with it.
Only a person takes a paper in; a search copies nothing into the archive and changes nothing at the source. The Google sign-in has the right `drive.readonly`. Passwords and sign-ins stay in the data folder of the module `inbox`, readable for whoever can open that folder; they are never shown again.

Tested with stand-ins for a mail server and for Google ([`tests/test_outside.py`](../tests/test_outside.py)), and once with hosted Patram on the sample mailbox and sample folder. **Not yet tried with a real Google account.**

### Three ways to add documents

PDF, JPG or PNG, in English or Hindi, up to 25 MB and 60 pages each.

1. **Upload** on the page Document Library, into a folder you name. A file put into the archive by hand is taken as well.
2. **API.** Make a key on the page, one for each program. It can add documents and ask whether they are read, nothing else. Only its hash is stored.
   ```bash
   curl -X POST http://127.0.0.1:8100/api/documents -H "Authorization: Bearer YOUR_KEY" -F "files=@memo.pdf" -F "folder=General"
   curl http://127.0.0.1:8100/api/documents/5 -H "Authorization: Bearer YOUR_KEY"      # waiting, reading, ready or failed
   ```
   Other computers reach it only after a start with `--phone`.
3. **A folder or an address**, looked at every minute, 15 minutes, hour or day: `D:\Circulars`, `\\server\share`, or `http://192.168.1.10/circulars/` (one file, or a page that lists files; only files of that same server are fetched).
   Nothing is changed there, and its folders keep their names. A newer file from the same place takes the place of the old one.

Patram reads each page once. "Remove" moves a file to the folder `.removed`. As soon as there is one document of your own that Patram has read, the sample circulars are no longer asked.
The demo has saved answers for the sample archive; other new documents are kept and found by name, but not read: that needs Patram itself.

**Measured** with hosted Patram on drawn papers: contracts, memos and circulars, clean, photocopied, photographed, faded or crooked, and invoices whose values were given ([`measure_archive.py`](measure_archive.py)). Each set was frozen before its first run.

| | first set, 52 cases | second set, 42 other cases, 18 with Hindi memos |
|---|---|---|
| right verdict | 49 | 36 |
| invoice with a problem let through | 2 of 28, both with Hindi memos | 0 of 22 |
| good invoice stopped | 0 of 24 | 0 of 20 |
| not certain, sent to a person | 1 | 5, all Hindi |
| Patram alone, all pages at once and one word as answer: right verdict | 5 | 7 |

After the first set the rules were repaired: Hindi memos are now read through a translation, and a doubtful paper never lets an invoice pass. The second set was then run once. Its last miss is an invoice that found no agreement at all; the page says nothing in such a case.
All cases without Hindi were right in both sets. With 22 problem invoices the true rate of misses could still be as high as about 13%.

```bash
python suite/measure_archive.py --split final --from-cache     # the second set; --split test gives 51, because the repairs came after its first run (49, kept in results_first.jsonl)
python suite/measure_find.py                                   # quick search among 12,000 pages: 40 of 48 first, 48 of 48 among the first five, 0.1 to 0.2 seconds each on an idle laptop
python suite/measure_chunks.py                                 # are the chunks the text of their page, also at the cuts? two seconds
```

The quick search was improved on the same 48 questions, so these are not a clean test.

**Tested by hand:** the page Document Library in the demo, also in the width of a phone; the sample archive with hosted Patram: five questions and three invoices, all as they should be.
**Not tested:** a share on another computer (`\\server\share`), the API from another computer, and real contracts or memos. G2B has no login for a server that wants one.

## If a module stops

The others keep working and the page says which one is missing. `run.py` starts a stopped module again, and a paper that was
being read is read again from the start.

## Limits

- One company on one computer, with several accounts. Every address listens on 127.0.0.1 only (with `--phone` the UI server also answers the local network).
- The modules use the measured code of each track as it is. Their quality is measured in the track folders, not here. `flow_test.py` measures the whole way.
- The answer about an invoice is new in the application (`invoice_note.py`). We tried it on the findings of 29 test invoices and read every text: 28 were
  written by Patram, 1 was the plain sentences of the program, and none contradicted the findings. We improved it on these same findings, so this is no clean test.
- The page writes the links. A record made through the API alone gets its ID when somebody opens the page.
- If a page prints no place of supply, Patram may fill in the seller's state. The invoice module then flags a correct sale to
  another state, and a person has to approve it.
