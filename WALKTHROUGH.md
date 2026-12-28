# Walkthrough: how to use G2B

*Verify Prior to Pay.* This page shows how to use the application, from its address to a paid purchase. What G2B does, how it works and how well it does it stands in the [README](README.md); [the write-up](writeup/G2B.pdf) joins both on two pages.

## Demo access & Testing

| | |
|---|---|
| **Live application** | **https://g2b.muwahid.org**, then the button **Demo only**. No account, no key, nothing to install |
| **Video** | **https://youtu.be/6277zZ02pHo**, 3 minutes |
| **Source code** | https://github.com/syehsyoh-dokling/G2B-Patram-Competition |
| **Write-ups**, two pages each | [**All tracks, the one we submit**](writeup/G2B.pdf), [Track 1](writeup/TRACK1.pdf), [Track 2](writeup/TRACK2.pdf), [Track 3](writeup/TRACK3.pdf), [Track 4](writeup/TRACK4.pdf) |
| **Test results** | **https://g2b.muwahid.org/#/results**, without an account; or the button **Test results (demo only): see here** on the first page, or System Settings → Accuracy Results |
| **Track 1 in the Playground** | import [`workflow7.json`](track1/dispatch/workflow7.json) and follow [this page](track1/dispatch/WALKTHROUGH.md) |

**G2B in one minute.** A wholesaler in India receives goods by truck and pays for them later. G2B follows one purchase under one number: the order or contract, the papers of the truck, the invoice, the books and the payment. Patram 1.5 reads the papers, the program
checks and calculates, and Patram words the result. What does not fit is stopped with its reason. What is not certain goes to a person.

**What you see in the demo.** You enter as a visitor of an invented company, Tapti Wholesale, on 18 December 2026. More than 100 purchases are there already: paid, waiting, held and refused.

**Five things to try, about five minutes:**

| | Open | Do | You should see |
|---|---|---|---|
| 1 | Truck Tracking → Manual Gate Clearance | choose "Vehicle numbers differ", **Use sample** | the truck is held, and the two numbers stand side by side |
| 2 | Invoices & Payments → Invoice Verification | choose "Round-off too large", **Use sample** | the invoice is not accepted: its round-off of 3.16 is more than one rupee. It also has no purchase order |
| 3 | System Settings → Upload Any Document | choose "All papers of a new vendor in one PDF", **Use sample** | one PDF becomes a vendor, a bank paper that waits for a person, and a price list in the archive |
| 4 | Live Archive → Ask Patram | press one of the prepared questions | an answer with the page it comes from |
| 5 | Reconciliation → Payment History | open a purchase | its way from the papers to the payment |

**Good to know**

- **Everybody shares the demo.** Papers may bring goods in only once, so "Papers agree" goes to a person if somebody used it before you. The data are renewed when the server restarts.
- **The demo replays Patram's answers** to the sample papers; they were saved when the hosted Patram read them. Everything after the answers runs live. Your own papers need Patram itself: `--mode hosted` with your key, or `--mode own` on your GPU.
- **All papers, companies, accounts and banks are invented**, and no real money moves.
- **"Your first login"** on the first page is for people whom a company has invited. A visitor does not need it.
- **Without the internet:** the same program starts on your own computer, see [1.1](#11-open-g2b).

## The way through this guide

1. **[Access, login, settings and users](#part-1-access-login-settings-and-users)**
2. **[POs & Contracts](#part-2-pos--contracts-where-a-purchase-begins)**: upload one, write one, or copy your mail to G2B.
3. **[The vendor and the bank account](#part-3-the-vendor-and-the-bank-account)**
4. **[Daily work](#part-4-daily-work-from-three-papers-to-a-finished-purchase)**: papers, gate, invoice, books, payment of goods and transport, report.
5. **[More to try](#part-5-more-to-try)**: what stops a truck, an invoice or a payment, the archive, customer bills, statements and tax.

The guide takes about fifteen minutes. All companies, papers, trucks, accounts and banks in it are invented, and no real money moves. Patram's answers were saved when it read these samples through the hosted API; everything after its answers (rules, calculation, register, sandbox payment) runs live.
A program follows the guide click by click in Chrome and compares what it finds with what is written here: `python suite/check_walkthrough.py`.

---

## Part 1. Access, login, settings and users

### 1.1 Open G2B

| | Online demo | On your own computer |
|---|---|---|
| **Open** | https://g2b.muwahid.org | the lines below, then http://127.0.0.1:8100 |
| **Log in** | button **Demo only** | button **Enter the demo** |
| **You are** | a visitor | root, the superadmin |
| **What is there** | a company in full work, more than 100 purchases | an empty company: you begin at the beginning |
| **Settings and users** | every page can be opened, no change is kept | everything can be changed |

**Only looking? Take the online demo:** all pages of the menu are open, also the settings and users of 1.3 and 1.4. Changes to them are refused, because everybody shares the demo. **To do every step yourself, take your own computer.**

```bash
pip install -r track2/requirements.txt -r track4/requirements.txt -r suite/requirements.txt
python suite/run.py --data suite/data/tour
```

No key, GPU or network connection is needed. The demo day is 18 December 2026. For a fresh start use another folder name after `--data`; if another program uses the port, add `--port 8200`.

With your own papers, start with `--mode hosted` (your key) or `--mode own` (Patram on your GPU). The first page then asks for the first account. That account is **root**: it sees every part of the company and is the only one that changes settings.

### 1.2 The menu

**English** and **हिन्दी** above the menu change the language of the menu, the forms and the most used words; longer explanations and the text of documents stay as they are. The menu at the left has seven groups; a click on a group opens its pages. Below, **Truck Tracking → Manual Gate Clearance** means: open the group Truck Tracking, then the page Manual Gate Clearance.

| Group | Pages |
|---|---|
| *(on top)* | Dashboard, POs & Contracts |
| **Truck Tracking** (Track 1) | Document Inbox, Manual Gate Clearance, Dispatch Approval, Arrival Log, Gate Camera |
| **Live Archive** (Track 2) | Document Library, Ask Patram |
| **Invoices & Payments** (Track 3 and the payments) | Invoice Verification, Vendor Directory, Supplier Payments, Freight & Rates |
| **Books & Ledger** (Track 4) | Purchase Register, Customer Billing, General Ledger, Financial Statements, Bank & Loan Reports, Journal Entry |
| **Reconciliation** | Purchase Report, Payment History, GST History, Tax Returns |
| **User Management** | Users & Roles, Mobile Devices |
| **System Settings** | Setup Checklist, Upload Any Document, Company Profile, Connections & Keys, AI Model, Email Integration, Folders & Drives, Camera Setup, Document Upload, Payment Automation, System Health, Accuracy Results |

### 1.3 First the settings

**System Settings → Setup Checklist** is a list of what is done and what is still open. Each line opens its page. A good order for a new company:

1. **Upload Any Document**: your own GST certificate fills in the Company Profile, the papers of your vendors fill in the Vendor Directory.
2. **Connections & Keys** or **AI Model**: where Patram runs.
3. **Email Integration**: the mailbox that gets the papers, and the account that sends the go-ahead.
4. **Camera Setup** and **Folders & Drives**, if you have them.
5. **Payment Automation** stays off until you know G2B.

![Setup Checklist: the list of steps, done and open](docs/walkthrough/use_01_setup.png)

| Page under **System Settings** | What you set | What happens with it |
|---|---|---|
| **Upload Any Document** | Any paper that tells who somebody is: a GST certificate, a visiting card, a cheque, an invoice, an order, a contract, a price list. One PDF may hold several | Patram says what each page is and reads the company on it; G2B enters it in the Company Profile, the Vendor Directory, POs & Contracts or the archive. If two looks differ on the name or the GSTIN, the paper waits with a filled form; other values that differ are left out. A bank account always waits for a person |
| **Company Profile** | Name, address and GSTIN of your company | The GSTIN is compared with the buyer on every invoice |
| **Connections & Keys** | Every connection on one page: model, mailboxes, Drive, sandbox bank, cameras, phones | Replace a key with your own. It is tested first; a saved key shows only its last four characters |
| **AI Model** | Hosted API, your own server, or the saved answers of the demo | The connection is tested before anything changes |
| **Email Integration** | *In:* the mailbox that gets the papers (Gmail, Zoho, Yahoo, Microsoft 365, any IMAP). *Out:* the account that sends, and who gets the go-ahead | The mailbox is only read: nothing is marked, moved or deleted. Known senders can start by themselves |
| **Folders & Drives** | A folder of this computer, a folder in the network (`\\server\share`), Google Drive | New papers are taken from there, or the place is only searched |
| **Camera Setup** | A folder with pictures or recordings of the gate, or a live camera (RTSP) | The film stays on the computer; only the picture of a vehicle goes to Patram |
| **Document Upload** | Upload contracts, price memos, gate rules, circulars | Patram reads every page. Prices in them are later compared with invoices |
| **Payment Automation** | Off. Limits for one bill and one day, and a switch for two people | Only for a vendor account that was paid before. With two people, whoever confirmed a new account cannot release the first payment to it |
| **System Health** | Nothing to set | Shows if every module is running |
| **Accuracy Results** | Nothing to set | The numbers of our tests, one part for each track: the result with its limits and its command, every single case with its paper, and Patram alone beside G2B. The same pages open without an account: **Test results (demo only): see here** on the first page |

![Email Integration: one account brings papers in, one sends the go-ahead](docs/walkthrough/use_02_email.png)

### 1.4 Then the people

1. **User Management → Users & Roles**, press **Create user**. Enter name and email.
2. Choose what this person sees: **Everything (root)**, or **A role below root**: gate guard, warehouse supervisor, purchase desk, accountant, finance manager, transport manager, auditor. The right side shows the menu this person will get. With **Own choice of parts** you tick the parts of the company yourself.
3. Only root and the finance manager may release payments. A gate guard sees the papers and trucks at the gate, but no books, no payments and not the mailbox itself; an auditor sees all parts and changes nothing. The server refuses the rest, not only the menu.
4. G2B shows a code, once. Give it to the person yourself; G2B sends no mail. It works once, for 24 hours.
5. The person opens the first page, presses **I have a code**, enters email and code, and chooses a password of at least 10 characters. That is the page **Your first login**.

| Page under **User Management** | What you set | What happens with it |
|---|---|---|
| **Users & Roles** | Accounts below root, each with a role | Each sees only what the role needs. Another program can do the same with `POST /api/people`, as root. A person sets the own password with a code that works once |
| **Mobile Devices** | Join a phone with the G2B app | The code decides what this phone may do |

---

## Part 2. POs & Contracts: where a purchase begins

Every purchase begins with an order or a contract. G2B keeps it and holds every later paper against it: the papers of the truck, the invoice and the payment.

For this part start with a folder of its own, `python suite/run.py --data suite/data/tour_po`: from the first confirmed order on, G2B expects an order for every new purchase. Parts 3 and 4 show a purchase without an order, in the folder `suite/data/tour`.

1. Open **POs & Contracts**. There are three ways to begin: **Upload your PO**, **Create a new PO** and **Contract**. A fourth needs no upload: mail the order to your vendor as always, with the mailbox of G2B in the copy (CC). Press **Use sample mail** to see it: the order appears in the list, and the dashboard asks you to confirm it. Open it, press **Do not use this paper**, and then **Use sample** for the way by hand.
2. Patram reads the paper twice. Compare the important lines with the picture beside them: PO/26-27/0418, Konkan Supplies, 80 packages of steel fasteners, Rs 3,12,807.62. A place where the two readings differ is marked.
3. Under **Good Corporate Governance check**, tick **Packing list** as well. Choose **One time use only**, leave **No auto approve**, and press **Yes, this is right**.
4. G2B asks if the order goes to the vendor now. Choose a vendor from the list: the rules compare its GSTIN and name with the order, and another vendor gets nothing. Or press **Manually sent**. In the demo no mail leaves the computer.
5. Add the truck **Papers agree** and press **Check its invoice**. The invoice keeps to the order, but the purchase is **On hold**: "Still missing: Packing list". Add the paper on this page. Patram says which kind of paper it is; if it is another one, a person has to accept it with a reason.
6. Add the same truck once more. The gate asks a person, because these papers let a truck through before. Write a reason and press **Receive the goods**, then **Check its invoice**. Now the order stops it: it is for one delivery only, and TX-000001 was that delivery.
7. **Create a new PO** opens a form with the fields that purchase orders in India carry. Press **Use sample** under "Your own format": Patram reads the layout, and the form and the print take over its labels, columns and terms.

The first lines of the page show the address to put in the copy (CC) of your mail; it comes from **System Settings → Email Integration**.

The tab **All POs & Contracts** lists every one of them, whichever way it came in: upload, form, email, API, folder or phone. Filter by kind, way, state, vendor, order date or a word, and save the rows for Excel.

With **Auto approve**, a purchase that has every paper and keeps to its order goes on without a person. The five conditions of the automatic payment still hold, and only the purchases with a problem are shown on top.

---

## Part 3. The vendor and the bank account

Before the first truck, G2B has to know what was agreed with the vendor and which bank account is really theirs.

1. **Live Archive → Document Library**, press **Add the sample archive**. It holds an invented contract, price memos, a gate rule and a freight notice in Hindi. (With your own data you upload them on the page of the vendor.)
2. **Invoices & Payments → Vendor Directory**, press **Add a vendor**. Supplier of goods, name `Konkan Supplies`, GSTIN `27ZZZFX4208G6ZD`, email `sales@konkan.example`. **Save and go on.**
3. **Email of the vendor.** Press **Add them**: papers from this address now count as papers of a known sender.
4. **Passbook or cancelled cheque.** Press **Use sample**. Patram reads the picture twice and fills in holder, account number and IFSC. Nothing is saved yet.
5. **How did you check it?** A person writes it down, for example "Called them on the number of the contract", and presses **Save this account**. Patram's reading alone never makes an account valid.
6. **Contracts and price memos.** They stand on the same page, with their folder in the archive.

![The vendor: email, bank account read from the passbook, confirmed by a person](docs/walkthrough/use_08_vendor.png)

The transport company is a vendor too. Add it the same way, kind **Transport company**: the goods and the transport are two payments to two companies.

| Behind the page | |
|---|---|
| Module `payments` | keeps the vendor and the confirmed account |
| Module `patram` | reads the passbook, the contract and the memos |
| Module `library` | files the papers under `Suppliers/Konkan Supplies 27ZZZFX4208G6ZD/` and keeps the prices found in them |

---

## Part 4. Daily work: from three papers to a finished purchase

### Start: three papers come in

A truck needs three papers: **tax invoice, e-way bill, lorry receipt**. They come in through the mailbox, a folder or drive, the G2B app on a phone, or an upload. A photo need not be neat: photos taken casually with a phone camera, of our sheets on a laptop screen, were read well in our test.

**Do:** **Truck Tracking → Document Inbox**, press **Use the sample papers of a phone**.

![Document Inbox: three pages of MH19CB4071 wait for their truck](docs/walkthrough/use_09_papers_in.png)

| On the page | Behind the page | Modules |
|---|---|---|
| Three small pictures, under each what it is, and the truck number | Patram says what each page is. Rules sort: three truck papers belong to the gate, one invoice to the invoice check, anything else to a person | `inbox` → `patram` |

### Step 1. Check before the drive

**Do:** press **Check before the drive**.

![The trip has its ID, the three papers agree](docs/walkthrough/use_10_gate.png)

| On the page | Behind the page | Modules |
|---|---|---|
| **TX-000001**. "Go-ahead given: the truck may drive" | The trip gets one ID that it keeps until the payment. Patram reads each paper four times, with other questions each time. Rules compare truck number, invoice number, GSTINs, amounts, packages and dates: **GO**, **HOLD** or **PERSON**. Patram writes the answer; the program checks every number in it | `transactions`, `trucks` → `patram` |

By itself in the background, for every trip: the papers are filed in the archive under the ID, and the truck number is compared with the news reports and court rulings that a person has added. A note is only for a person to read; it does not change the decision.

### Step 2. The go-ahead goes out

**Do:** open **Truck Tracking → Dispatch Approval**.

![Four mails: truck owner, driver, gate, purchase desk](docs/walkthrough/use_11_goahead.png)

| On the page | Behind the page | Modules |
|---|---|---|
| Who was told: the truck owner (Sahyadri Roadlines), the driver on duty, Gate 1 and the purchase desk | Sent once for each person. A HOLD sends no go-ahead. The demo keeps the mails in the outbox | `passes` |

### Step 3. The truck arrives at the gate

**Do:** **Truck Tracking → Gate Camera**, press **Use the sample pictures**. Then open **Truck Tracking → Arrival Log**.

![Arrival Log: one truck with papers in order, one without papers](docs/walkthrough/use_12_arrivals.png)

| On the page | Behind the page | Modules |
|---|---|---|
| MH19CB4071: papers in order. GJ05HK7723: no papers for this number | Patram reads the number plate twice. The program finds the trip with this number and compares again, now with the plate and the day of arrival | `camera` → `patram`, `trucks` |

### Step 4. Check the invoice

**Do:** open TX-000001 (it is a link on every page, and stands on the **Dashboard**) and press **Check its invoice**.

| On the page | Behind the page | Modules |
|---|---|---|
| "Approve: invoice is in order", a status for every value | Patram reads the invoice again. Code works out the GST, the total, the rounding and the check digits of the GSTINs, and looks for the same invoice twice | `invoices` → `patram` |

### Step 5. Into the books

**Do:** press **Add to the books**.

| On the page | Behind the page | Modules |
|---|---|---|
| "In the books", tax credit ₹28,942.27 | The bill enters **Books & Ledger → Purchase Register**, and the journal under **Books & Ledger → General Ledger** | `books`, `ledger` |

### Step 6. The agreed price stops the payment

A few seconds later the page turns red. The invoice is calculated correctly, but it charges Rs 2,512.35, and the price memo of the vendor says Rs 2,450.00.

![Price too high: the memo of the vendor beside the invoice](docs/walkthrough/use_14_price.png)

| On the page | Behind the page | Modules |
|---|---|---|
| The memo and the invoice side by side | Every invoice is compared with the contract and the memos in force on its day. Until a person decides, no payment can be prepared. The same holds if a price paper of the vendor could not be read | `library` |

**Do:** ask for a corrected invoice, or write a reason and press **Accept this invoice**. The reason is kept.

### Step 7. Pay the goods

**Do:** press **Prepare the payment**, then **Approve and pay**.

![The payment: account compared, last day worked out, a person approves](docs/walkthrough/use_15_pay.png)

| On the page | Behind the page | Modules |
|---|---|---|
| Amount ₹1,89,732.67, account, last day to pay (2 January 2027), then "Paid (sandbox)" | The account on the bill is compared with the confirmed account of the vendor. Paid before? Steps before passed? Then the order goes to the sandbox, and its answer comes back with a reference | `payments` → `bank` |

### Step 8. Pay the transport

The purchase now says "Goods paid, transport open". All open payments, with their last day, stand under **Invoices & Payments → Supplier Payments**.

**Do:**
1. **Invoices & Payments → Vendor Directory**, add `Sahyadri Roadlines` as **Transport company**, with account `990200448812305`, IFSC `SYNB0004208` and how you checked it.
2. **Invoices & Payments → Freight & Rates**, **Add a price by hand**: Sahyadri Roadlines, Maharashtra to Gujarat, one tonne, 1850, from 1 December 2026. (**Read prices from a contract** lets Patram read them.)
3. Open the trip on the same page: 1,152 kg make ₹2,131.20. Press **Prepare the payment**, then **Approve and pay**.

![Freight & Rates: weight from the lorry receipt, times the agreed price](docs/walkthrough/use_17_transport.png)

| On the page | Behind the page | Modules |
|---|---|---|
| Lorry receipt, agreed price, amount | Patram reads route and weight on the lorry receipt. Code multiplies. The amount is never taken from the page of the browser. The same lorry receipt cannot be paid twice | `freight` → `payments` → `bank` |

### End: the loop is closed

**Do:** open **Reconciliation → Purchase Report**.

![Purchase Report: one purchase finished, one on hold, one that needs a person](docs/walkthrough/use_19_report_all.png)

One row for each purchase, from its papers to its payment. A purchase is **Finished** only when goods and transport are both paid. To see the other states as in the picture, start two samples under **Truck Tracking → Manual Gate Clearance**: "Vehicle numbers differ" and "A value is covered".

- **Filter** by day, state, vendor, or any word: truck, invoice, ID, reference of the bank.
- **Table for Excel** gives the rows that you see. **Print** prints them.
- **Reconciliation → Payment History**: every payment with its day, company, amount and bank reference. Choose truck service or goods, then one truck company or one supplier.
- **Reconciliation → GST History** (root account): GST month by month, and every bill and sale behind it.
- Open the ID to see **What happened**: every step with its time.

![The diary of one trip](docs/walkthrough/use_21_diary.png)

### The whole day in one table

| | Start | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | End |
|---|---|---|---|---|---|---|---|---|---|---|
| **Step** | Papers in | Check | Go-ahead | Gate | Invoice | Books | Price | Pay goods | Pay transport | Report |
| **Module** | inbox | trucks | passes | camera | invoices | books | library | payments | freight | ui |
| **Who acts** | nobody | clerk | nobody | nobody | clerk | clerk | person, if it differs | approver | approver | anybody |

The modules do not call each other. `ui` hands the result of one to the next, and `transactions` keeps the ID and the diary. **Who acts** is the demo. With "Start by itself" for known senders, papers are checked without a click; with **Payment Automation**, the steps after the gate go on without a click while the page is open. Both are off until a person switches them on.

---

## Part 5. More to try

### 5.1 A mailbox, a recording of the gate, and a payment without a click

1. On the dashboard press **Check the mail now**. Four sample emails come in. Open **Truck Tracking → Document Inbox**: the three papers of MH19DA2278 wait for their truck, two invoices go to the invoice check, and a circular from an unknown sender waits for a person.
2. Open **Truck Tracking → Gate Camera** and press **Use the sample recording**. A person walks through the gate, then a truck drives in and stops. Only the truck is photographed, at 08:51:53 on 11 December, and its number is read. The page says **Its papers are here**.
3. Press **Compare with the papers of Konkan Supplies**. The truck may be received.
4. **System Settings → Payment Automation**, press **Switch on**. Open the purchase again and only watch: invoice check, books and payment follow by themselves, until **Paid automatically (sandbox)**.
   This works because all five conditions hold, among them that an earlier payment to this account arrived (part 4) and that both limits are kept. The transport is still open: nobody agreed a price with this truck company yet.
5. Leave it on for 5.2, or press **Switch off**.

### 5.2 A correct invoice that must not be paid

Go back to **Truck Tracking → Document Inbox**, open "please use our new bank account" and press **Start the check**. The invoice itself is in order, so it passes the check and enters the books. (With the sample archive from part 3, G2B first says **Price too high**; accept it with a reason to go on.)
Then the payment is put on **hold**, also with Payment Automation on: the bill asks for an account ending 0467, the account saved for this supplier ends in 4821. The note says to call the supplier on a number you already have.

### 5.3 What stops a truck

Open **Truck Tracking → Manual Gate Clearance**. Under **Try the gate with sample papers** use these samples:

| Sample | Answer |
|---|---|
| Vehicle numbers differ | HOLD. RJ17BJ4605 on the e-way bill, RJ17BJ1605 on the lorry receipt, with two possible repairs |
| Another truck at the gate | HOLD. The plate shows MH19DA2271, the papers are for MH19DA2278 |
| E-way bill ended on the way | HOLD. Valid until 11 December, the truck came on 12 December |
| A value is covered | PERSON. A value on the lorry receipt was struck out, so a person looks and decides. The values themselves cannot be typed over |

Every answer has the same three parts: what **Patram read**, what **the program worked out**, and the **answer** in words. The page says who wrote the answer. This is a truck that may go on ("With a picture of the truck"):

![GO: the three papers agree and the goods may be received](docs/walkthrough/app_go.png)

This one needs a person ("A value is covered"):

![PERSON: a value on the lorry receipt is covered](docs/walkthrough/app_person.png)

When a person has to look, **Correct the values** opens. The rules then run again; a paper that really differs still does not pass.

**A truck before its papers.** Under **Truck Tracking → Gate Camera** the truck waits instead. **Add its papers** takes photos of what the driver carries; in the demo **Use the sample papers** does the same.

![A truck on hold](docs/walkthrough/app_hold.png)

**A truck whose papers never came.** The same page is a form for the person at the gate:

1. Choose the first document that the driver really carries, and press **Browse file**. **Add another document** gives the next row. In the demo, **Fill in sample documents** fills three rows.
2. **Submit to the Document Inbox** opens as soon as every row has its file. The papers then stand among the letters from email, folders and phones, and go the same way from there.
3. If one of the three papers was not brought, G2B says which one, and the truck waits for a person. If Patram takes a page for another paper than the one you chose, a person looks as well.

**A camera that puts its pictures in a cloud.** Under **Truck Tracking → Gate Camera** you see where the pictures come from: from the first start a folder is connected, even if it is empty. The [online demo](https://g2b.muwahid.org) is also connected to an example cloud, <https://camera-g2b.muwahid.org>. Press **A truck comes to the gate** there: a few seconds later the truck stands in G2B with its number, and if its papers were checked before the drive, they are joined by themselves. The trucks are drawings. Your own address goes in under **System Settings → Camera Setup**: a list of pictures as JSON, or the folder page of a web server.

### 5.4 What stops an invoice

Open **Invoices & Payments → Invoice Verification**. "Round-off too large" is flagged: 3.16 is more than one rupee. "No supplier GSTIN" goes to a person, because the value could not be read.

### 5.5 The books, also in Hindi

Open **Books & Ledger → Purchase Register**. The register shows the tax credit by month and rate. The button हिन्दी changes the language. Ask the register "How many bills are above 20,000 rupees?", or download the CSV file and the two files for Tally.
Then press **New purchase** on the dashboard and, under "I only have a supplier bill", use the sample "Supplier GSTIN is not valid": its last character does not fit the others. Only this value is asked for, beside the picture, and the tax credit waits.

### 5.6 Ask the documents

Open **Live Archive → Ask Patram**.

- "What is the present fee for an income certificate?" gives 45 Rs, from FEE/01/2026.
- The Hindi question about fishing without a licence gives Rs 2,500, from FSH/03/2026, page 2.
- "What percentage of all girls trained in athletics?" gives 30.1 per cent. DuckDB calculated it over the table that Patram read.
- "What is the fee for a birth certificate at the service counter?" is not in the library, and the page says so.

Each source is a link to its page.

The demo also shows, for each of eleven pages of the menu, one question in English and one in Hindi. The first of them brings the sample archive (5.7, step 1) along by itself. An example is "Within how many days after the goods were accepted does the buyer pay?" under **Supplier Payments**. One of them, the price of a pallet of cement, is not in the archive, and Patram says so.

**Ask about a truck.** Type its number, or "What is the status of truck MH19DA2278?", here or in the search of the dashboard. The answer comes from the records of G2B: its purchases, what the gate said, and when the camera saw it. A truck without a record gets "no history", the rulings, reports and archive pages in G2B that print the number (or, in a ruling, only its last four digits), and links to VAHAN, the e-way bill site, news and court rulings. G2B does not follow a truck on the road and does not search the web by itself: you open the links.

**All scenes of the video, without a key:** `python suite/record_scenes.py` starts the demo with four trucks, one invoice, a gate picture and the sample archive, and prints what to type on both pages of Live Archive. `--check` plays all thirteen scenes and compares them.

**A company in full work, without a key:** `python suite/simulate.py` sends 111 purchases through the API and leaves them at every stage, from a truck on the road to a payment that the bank returned. It takes about five minutes; then open http://127.0.0.1:8400.

### 5.7 The archive: find a paper, and find what does not fit

1. Open **Live Archive → Document Library** and press **Add the sample archive**, if part 3 did not add it: an invented supplier with a contract, two price memos, a gate rule and a freight notice in Hindi.
2. Type `damaged 48 hours`. The contract appears while you type, with **page 3 of 3**, its folder, the picture of the page and the original file. Type `fastners` with the mistake: it is shown for `fasteners`.
3. Ask Patram: "What credit does the seller give for each full week of a late delivery?" The answer names the contract, its folder and the page.
4. Press **New purchase** and use the invoice sample "Asks for another bank account" (SYN/26-27/2991). The invoice check approves it: the sums are right. After a few seconds the page says **Price too high**:
   the invoice charges Rs 2,512.35 for one package, but the price memo in force since 10 December gives Rs 2,450.00. For 40 packages that is Rs 2,494.00 too much. Memo and invoice stand side by side.
5. Accept it with a reason, or leave it. Until then no payment can be prepared.
6. In **Document Library**, open the folder of the supplier, then **Trips**: the papers were filed there by themselves, under the ID of the purchase.

**A memo that is only in a mailbox.** Do this without the sample archive:

1. Start with an empty data folder and use the invoice sample "Asks for another bank account". Nothing is wrong with its price, because no price paper is known.
2. In **Document Library**, type `price steel fasteners` and press **Search email and drives too**. The sample mailbox holds a mail of the supplier with a price memo. Press **Put into the archive**.
3. After a few seconds the same invoice stands under **Does not fit**: the price is too high.
4. Ask: "What does Narmada Roadlines charge for each hour of waiting?" The archive has no answer, so G2B looks outside by itself and finds a rate card in the sample office folder, page 2. Take it in, and the question is answered: Rs 425.00.

There are three ways to add your own documents: upload, API with a key, and a folder or an address in your network. In the demo they are kept but not read; with `--mode hosted` or `--mode own` Patram reads them.

### 5.8 Bill a customer, and see the money of the whole company

The first page also has **Forgot password?**, which says whom to ask for a new code. On a G2B on the internet it ends with **Demo only**: a second G2B with sample papers and saved answers, apart from the real company, where settings, folders and users stay closed (`run.py --demo-at`, [`suite/visitors.py`](suite/visitors.py)).

1. Log out. On the first page press **Truck company** under "Enter the demo". This account sees one group, **Books & Ledger**, with four pages: Customer Billing, General Ledger, Financial Statements and Journal Entry.
2. **Customer Billing**, **Add a price by hand**: from Maharashtra, to Gujarat, for one tonne, 2100, from day 1 April 2026.
3. Press **Use the sample receipt**. Patram's saved reading fills in the route, 2,000 kg and LR-20936. Type a customer, for example Konkan Supplies, press **Work out the amount**: ₹4,200.00. Issue the bill, then press **The money came in**.
4. Log out and enter as **Operations**. Open **Books & Ledger → Journal Entry**, then **Upload a table**. Take "Empty table to fill", write the three rows below into it, and choose it. Look at the rows, then press **Enter 3 rows**.

   | Date | Money in | Money out | What for | Cash or bank | Name | GST rate |
   |---|---|---|---|---|---|---|
   | 05/12/2026 | | 4500 | Rent | Bank | Landlord | |
   | 08/12/2026 | | 800 | Electricity | Cash | | |
   | 10/12/2026 | 11800 | | Sale | Bank | Old racks | 18 |

5. Log out and press **Enter the demo**. This is root: all entries stand in one journal under **Books & Ledger → General Ledger**, and **Financial Statements → Money of the company** adds up the parts. The accounts are made under **User Management → Users & Roles**.

### 5.9 The statements, the bank and the tax office

Stay in the root account. Nothing is typed twice: every page here is worked out from the one journal.

1. **Books & Ledger → Financial Statements.** Trial balance, profit and loss, balance sheet, bills to pay, customers who owe. The profit says **not available**, because bills alone do not tell what is left on the shelf.
2. **Books & Ledger → Journal Entry**, part **Stock count**: value `150000`, press **Enter the count**. Now the profit and the balance sheet are complete.
3. **Books & Ledger → Bank & Loan Reports.** The table for a loan form, working capital with the highest bank finance by two methods, the stock statement with the drawing power, and a letter to the bank. Patram writes its sentences, the program puts in the figures.
4. **Reconciliation → Tax Returns.** Drafts of GSTR-3B, GSTR-1, GSTR-9 and the figures for ITR-4. In GSTR-3B of December the GST on the old racks (₹900.00 CGST and ₹900.00 SGST) is paid with the IGST credit of the bills, and ₹0.00 in cash.
5. Each statement can be downloaded for Excel or printed. Nothing is filed: G2B prepares the figures, a person files.

![Tax Returns: GSTR-3B, worked out from the journal](docs/walkthrough/use_23_tax.png)

Two other calculations check these pages: `python track4/crosscheck.py` (Beancount, a separate bookkeeping program) and `python track4/crosscheck_tax.py` (the tax returns and bank forms, worked out a second time).

## What this tour does not show

- **Mailboxes.** Outlook was tested with a real mailbox. Gmail, Zoho, Yahoo and other IMAP mailboxes go through the same code, so we expect them to work, but we have not tried them.
- **No real truck.** The recording and the pictures of trucks are drawings. Two real camera recordings, of a car and a bus, were tested apart from this tour.
- **No real Google Drive account** has been read by us through the sign-in. That code is tested with a stand-in.
- **No real money.** Payments end in a sandbox, on purpose. The way there is built like production: with your own keys G2B speaks to the official test system of Airwallex, every order has a number so that it is not paid twice, and the state comes back from the bank. The live address is refused in this version.
