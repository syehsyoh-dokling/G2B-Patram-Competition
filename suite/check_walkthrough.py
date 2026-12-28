"""Follow WALKTHROUGH.md in a real browser, click by click, against fresh demo copies, and compare the page with what the text promises.

  python suite/check_walkthrough.py            # about 2 minutes; needs Google Chrome and `pip install websockets`; no key, no network
  python suite/check_walkthrough.py memo       # one tour: main, more, memo, order or short

main   WALKTHROUGH.md, parts 1, 3 and 4, and 5.1, 5.2, 5.8, 5.9      more   5.3 to 5.7      memo   5.7, a memo that is only in a mailbox      order   part 2, POs & Contracts
short  the mail of the day and the three answers of the gate, then the truck with GO up to the payment
Every page is opened through the menu, by the names that stand in the text. The table of the menu in the text is compared with the menu itself.
"""
from __future__ import annotations

import asyncio
import base64
import json
import os
import re
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import urllib.request
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CHROME = next((c for c in (os.environ.get("CHROME"), "C:/Program Files/Google/Chrome/Application/chrome.exe", shutil.which("google-chrome"), shutil.which("chromium"),
                           "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome") if c and Path(c).exists()), None)
PORTS = {"main": 8740, "more": 8430, "memo": 8460, "order": 8830, "short": 8700}  # each tour needs 16 ports, and one more for Chrome

HELP = r"""
window.W = ms => new Promise(r => setTimeout(r, ms));
window.M = () => document.querySelector('#main');
window.books = () => document.querySelector('#main iframe').contentDocument;
window.text = () => M().innerText + (document.querySelector('#main iframe') ? '\n' + (books().body ? books().body.innerText : '') : '');
window.until = async (f, ms = 15000) => { const t = Date.now(); while (Date.now() - t < ms) { try { const x = f(); if (x) return x; } catch (e) {} await W(150); } throw new Error('waited in vain'); };
window.has = (re, ms) => until(() => re.test(text()), ms).catch(() => { throw new Error('not on the page: ' + re); });
window.hasNot = re => { if (re.test(text())) throw new Error('should not be on the page: ' + re); };
window.btn = (re, box) => [...(box || document).querySelectorAll('button, a')].find(b => b.offsetParent && !b.disabled && re.test(b.innerText.trim()) && !b.closest('#nav'));
window.press = async (re, box) => { const b = await until(() => btn(re, box)).catch(() => { throw new Error('no button ' + re); }); b.click(); await W(500); return b; };
window.menu = async (group, page) => {  // by the names a person sees
  const words = e => [...e.childNodes].filter(n => n.nodeType === 3).map(n => n.textContent).join('').trim();
  if (group) { const g = [...document.querySelectorAll('#nav .group > button')].find(b => words(b) === group); if (!g) throw new Error('no group ' + group); if (g.getAttribute('aria-expanded') !== 'true') g.click(); await W(200); }
  const a = [...document.querySelectorAll('#nav a')].find(a => words(a) === page && a.offsetParent && (!group || words(a.closest('.group').querySelector('button')) === group));
  if (!a) throw new Error('no page ' + page + ' under ' + group);
  if (location.hash === a.getAttribute('href')) draw(); else a.click();
  await W(500); await until(() => M().children.length); await W(300);
};
window.put_ = (e, v) => { e.value = v; e.dispatchEvent(new Event('input', {bubbles: true})); e.dispatchEvent(new Event('change', {bubbles: true})); };
window.box_ = (label, box) => { const l = [...(box || M()).querySelectorAll('label')].find(l => l.offsetParent && l.innerText.trim().startsWith(label)); if (!l) throw new Error('no field ' + label); return l.querySelector('input, select, textarea') || document.getElementById(l.htmlFor); };
window.fill = (o, box) => { for (const [k, v] of Object.entries(o)) { const e = box_(k, box), x = e.tagName === 'SELECT' ? [...e.options].find(q => q.text === v || q.value === v) : null; if (e.tagName === 'SELECT' && !x) throw new Error(k + ' has no ' + v); put_(e, x ? x.value : v); } };
window.section = h => { const e = [...M().querySelectorAll('section, form')].filter(s => s.querySelector('h2') && s.querySelector('h2').innerText.trim().startsWith(h)).at(-1); if (!e) throw new Error('no part ' + h); return e; };
window.unfold = async t => { const s = [...M().querySelectorAll('summary')].find(s => s.innerText.trim().startsWith(t)); if (!s) throw new Error('nothing to open: ' + t); s.parentElement.open = true; await W(200); return s.parentElement; };
window.sample = async t => { const s = await until(() => [...M().querySelectorAll('select')].find(s => s.offsetParent && [...s.options].some(o => o.text === t))).catch(() => { throw new Error('no sample ' + t); }); put_(s, [...s.options].find(o => o.text === t).value);
  await press(/^Use sample/, s.closest('section, form, div.row')); await until(() => location.hash.startsWith('#/tx/')); await W(1200); };
window.same = (a, b) => { if (JSON.stringify(a) !== JSON.stringify(b)) throw new Error('got ' + JSON.stringify(a) + ' instead of ' + JSON.stringify(b)); };
window.file = (input, name, text, type) => { const d = new DataTransfer(); d.items.add(new File([text], name, {type})); input.files = d.files; input.dispatchEvent(new Event('change', {bubbles: true})); };
window.get = async u => { const r = await fetch(u); if (!r.ok) throw new Error(u + ' ' + r.status); return r.text(); };
window.enter = async who => { await until(() => btn(/^Enter the demo$/)); await press(who); await until(() => [...document.querySelectorAll('#nav a')].some(a => !a.hidden)); await W(1200); };
window.leave = async () => { await press(/^Log out$/, document.getElementById('who')); };
"""


def menu_in_text() -> list:
    """The table of part 1: [[group, [pages]]]"""
    rows = re.findall(r"^\| (\*\(on top\)\*|\*\*[^|]+\*\*[^|]*) \| ([^|]+) \|$", (ROOT / "WALKTHROUGH.md").read_text(encoding="utf-8").split("### 1.2")[1].split("### 1.3")[0], re.M)
    return [["" if g.startswith("*(") else re.match(r"\*\*(.+?)\*\*", g)[1], [p.strip() for p in pages.split(",")]] for g, pages in rows]


MAIN = [
    ("1 The table of the menu is the menu", "const w = e => [...e.childNodes].filter(n => n.nodeType === 3).map(n => n.textContent).join('').trim(); same([['', [...document.querySelectorAll('#nav > a')].map(w)], ...[...document.querySelectorAll('#nav .group')].map(g => [w(g.querySelector('button')), [...g.querySelectorAll('.subs a')].map(w)])], MENU_IN_TEXT)"),
    ("1.2 Setup Checklist: each line opens its page", "await menu('System Settings', 'Setup Checklist'); const n = M().querySelectorAll('a[href^=\"#/\"]').length; if (n < 5) throw new Error(n + ' links')"),
    ("3.1 The sample archive", "await menu('Live Archive', 'Document Library'); await press(/^Add the sample archive/); await W(3000)"),
    ("3.2 Add a vendor", "await menu('Invoices & Payments', 'Vendor Directory'); await press(/^Add a vendor/); fill({'Name': 'Konkan Supplies', 'GSTIN': '27ZZZFX4208G6ZD'}); put_(document.getElementById('v_emails'), 'sales@konkan.example'); await press(/^Save and go on/)"),
    ("3.3 Its email becomes a known sender", "await press(/^Add them/); await W(800)"),
    ("3.4 The passbook is read, nothing is saved yet", "await press(/^Use sample/); await has(/Patram read: KONKAN/)"),
    ("3.5 A person says how it was checked", "put_(document.getElementById('a_how'), 'Called them on the number of the contract'); await press(/^Save this account/); await has(/4821/)"),
    ("3.6 Contracts and memos stand on the page", "await has(/contract/i); await has(/memo/i)"),
    ("4 Three papers come in", "await menu('Truck Tracking', 'Document Inbox'); await press(/^Use the sample papers of a phone/); await until(() => btn(/^Check before the drive/)); await has(/MH19CB4071/)"),
    ("4.1 Check before the drive", "await press(/^Check before the drive/); await has(/Go-ahead given: the truck may drive/); await has(/TX-000001/); await W(2500)"),
    ("4.2 Four people are told", "await menu('Truck Tracking', 'Dispatch Approval'); await has(/MH19CB4071/); for (const x of [/Sahyadri Roadlines/, /Driver on duty/, /Gate 1/, /Purchase desk/]) await has(x)"),
    ("4.3 The truck arrives", "await menu('Truck Tracking', 'Gate Camera'); await press(/^Use the sample pictures/); await W(5000); await menu('Truck Tracking', 'Arrival Log'); await has(/MH19CB4071/); await has(/GJ05HK7723/); await has(/no papers/i)"),
    ("4.4 Check its invoice", "location.hash = '#/tx/TX-000001'; await W(1500); await press(/^Check its invoice/); await has(/Approve: invoice is in order/i)"),
    ("4.5 Into the books, tax credit 28,942.27", "await press(/^Add to the books/); await has(/In the books/)"),
    ("4.6 The agreed price stops the payment", "await has(/2,512\\.35/, 40000); await has(/2,450\\.00/); await has(/Price too high/); if (btn(/^Prepare the payment/)) throw new Error('the payment can be prepared');"),
    ("4.6 Accepted with a reason", "put_([...M().querySelectorAll('input')].find(i => i.offsetParent && /reason/i.test(i.placeholder)), 'Agreed on the phone for this delivery'); await press(/^Accept this invoice/); await has(/28,942\\.27/)"),
    ("4.7 Pay the goods, last day 2 January 2027", "await press(/^Prepare the payment/); await until(() => btn(/^Approve and pay/)); await has(/2 January 2027/); await has(/1,89,732\\.67/); await press(/^Approve and pay/); await has(/Paid \\(sandbox\\)/)"),
    ("4.8 The report says transport open", "await menu('Reconciliation', 'Purchase Report'); await has(/Goods paid, transport open/)"),
    ("4.8 The transport company and its account", "await menu('Invoices & Payments', 'Vendor Directory'); await press(/^Add a vendor/); put_(document.getElementById('v_kind'), 'transport'); fill({'Name': 'Sahyadri Roadlines'}); await press(/^Save and go on/); await until(() => document.getElementById('a_how')); for (const [k, v] of Object.entries({a_holder: 'SAHYADRI ROADLINES', a_account: '990200448812305', a_ifsc: 'SYNB0004208', a_how: 'Called them on the number of the contract'})) put_(document.getElementById(k), v); await press(/^Save this account/); await has(/2305/)"),
    ("4.8 Add a price by hand", "await menu('Invoices & Payments', 'Freight & Rates'); const d = await unfold('Add a price by hand'); fill({'Transport company': 'Sahyadri Roadlines', 'From (': 'Maharashtra', 'To (': 'Gujarat', 'Price is for': 'tonne', 'Price (': '1850', 'From day': '2026-12-01'}, d); await press(/^Save this price/, d); await has(/1,850\\.00/)"),
    ("4.8 1,152 kg make 2,131.20", "await menu('Invoices & Payments', 'Freight & Rates'); await press(/^TX-000001|2,131\\.20/); await W(800); await has(/1,152 kg/); await has(/2,131\\.20/); await press(/^Prepare the payment/); await until(() => btn(/^Approve and pay/)); await press(/^Approve and pay/); await W(2500)"),
    ("4 End: Finished in the report", "await menu('Reconciliation', 'Purchase Report'); await has(/Finished/); if (!(await get('/api/report.csv')).includes('TX-000001')) throw new Error('csv')"),
    ("4 End: the other states", "for (const s of ['Vehicle numbers differ', 'A value is covered']) { await menu('Truck Tracking', 'Manual Gate Clearance'); await sample(s); await has(/Answer/); } await menu('Reconciliation', 'Purchase Report'); await has(/On hold/); await has(/Needs a person/)"),
    ("4 End: Payment History, both kinds", "await menu('Reconciliation', 'Payment History'); await has(/1,89,732\\.67/); await has(/2,131\\.20/); fill({'Paid for': 'freight'}); await W(1500); hasNot(/1,89,732\\.67/); await has(/Sahyadri/i); fill({'Paid for': ''}); await W(800)"),
    ("4 End: GST History", "await menu('Reconciliation', 'GST History'); await has(/28,942\\.27/)"),
    ("4 End: What happened", "location.hash = '#/tx/TX-000001'; await W(1500); await has(/What happened/)"),
    ("5.1 Four emails", "await menu('', 'Dashboard'); await press(/^Check the mail now/); await W(5000); await menu('Truck Tracking', 'Document Inbox'); await has(/MH19DA2278/); await has(/new bank account/i); await has(/not on your list/)"),
    ("5.1 The recording: one truck at 08:51:53", "await menu('Truck Tracking', 'Gate Camera'); await press(/^Use the sample recording/); await has(/08:51:53/, 30000); await has(/Its papers are here/, 20000); await has(/11 December/)"),
    ("5.1 Compare with the papers", "await press(/^Compare with the papers of Konkan Supplies/); await until(() => location.hash.startsWith('#/tx/')); await has(/Answer/); window.TRIP = location.hash.split('/')[2]"),
    ("5.1.4 Payment Automation: the next steps without a click", "await menu('System Settings', 'Payment Automation'); await press(/^Switch on/); await has(/Automatic payment\\s*On/); location.hash = '#/tx/' + window.TRIP; await has(/Paid automatically \\(sandbox\\)/, 60000); await has(/The transport is still open/); await menu('Reconciliation', 'Payment History'); await has(/SYN\\/26-27\\/2938/)"),
    ("5.2 The invoice passes, the price is too high", "await menu('Truck Tracking', 'Document Inbox'); [...M().querySelectorAll('li a, li button')].find(l => /please use our new bank account/i.test(l.innerText)).click(); await W(900); await press(/^Start the check/); await until(() => location.hash.startsWith('#/tx/')); await has(/Approve: invoice is in order/i); await has(/Price too high/, 40000)"),
    ("5.2 Hold: account 0467 instead of 4821", "put_([...M().querySelectorAll('input')].find(i => i.offsetParent && /reason/i.test(i.placeholder)), 'Agreed on the phone'); await press(/^Accept this invoice/); await has(/0467/, 30000); await has(/4821/); await has(/Hold: do not pay/); if (btn(/^Approve and pay/)) throw new Error('can be paid')"),
    ("5.1.5 Switch it off", "await menu('System Settings', 'Payment Automation'); await press(/^Switch off/); await has(/Automatic payment\\s*Off/)"),
    ("5.8.1 The truck company sees four pages", "await leave(); await enter(/^Truck company$/); same([...document.querySelectorAll('#nav a')].filter(a => !a.hidden).map(a => a.firstChild.textContent.trim()), TRUCK_PAGES)"),
    ("5.8.2 A price by hand", "await menu('Books & Ledger', 'Customer Billing'); const d = await unfold('Add a price by hand'); fill({'From (': 'Maharashtra', 'To (': 'Gujarat', 'Price is for': 'tonne', 'Price without': '2100', 'From day': '2026-04-01'}, d); await press(/^Save this price/, d); await has(/2,100\\.00/)"),
    ("5.8.3 The sample receipt makes a bill of 4,200", "await press(/^Use the sample receipt/); await until(() => box_('Lorry receipt number').value === 'LR-20936'); if (Number(box_('Weight in kg').value) !== 2000) throw new Error('weight'); fill({'Customer': 'Konkan Supplies'}); await press(/^Work out the amount/); await has(/4,200\\.00/); await press(/^Issue the bill/); await until(() => /billing\\/\\d/.test(location.hash)); await press(/^The money came in/); await has(/4,200\\.00 came in, ₹0\\.00 is open/)"),
    ("5.8.4 Operations upload a table", "await leave(); await enter(/^Operations$/); await menu('Books & Ledger', 'Journal Entry'); await press(/^Upload a table/); const empty = (await get('/static/money_table.csv')).trim(); file(M().querySelector('input[type=file]'), 'december.csv', empty + '\\n05/12/2026,,4500,Rent,Bank,Landlord,,\\n08/12/2026,,800,Electricity,Cash,,,\\n10/12/2026,11800,,Sale,Bank,Old racks,,18\\n', 'text/csv'); await has(/december\\.csv/); await press(/^Enter 3 rows$/); await has(/Rent/); await W(500)"),
    ("5.8.5 Root sees one journal", "await leave(); await enter(/^Enter the demo$/); await menu('Books & Ledger', 'General Ledger'); await has(/4,200\\.00/); await has(/4,500\\.00/); await has(/1,89,732\\.67/); hasNot(/Invalid Date|Does not fit/)"),
    ("5.8.5 Money of the company", "await menu('', 'Dashboard'); await has(/Money of the company|Money and books/)"),
    ("5.9.1 Without a stock count there is no profit", "await menu('Books & Ledger', 'Financial Statements'); await has(/The stock was never counted/); await has(/Profit before tax\\s+not available/)"),
    ("5.9.2 A stock count", "await menu('Books & Ledger', 'Journal Entry'); const f = section('Stock count'); put_(document.getElementById('stockvalue'), '150000'); await press(/^Enter the count/, f); await W(800); await menu('Books & Ledger', 'Financial Statements'); await has(/1,50,000\\.00|Changes in inventories/); hasNot(/never counted/); await has(/Profit before tax\\s+-?[\\d,]+\\.\\d\\d/)"),
    ("5.9.3 The letter to the bank", "await menu('Books & Ledger', 'Bank & Loan Reports'); await press(/^Letter to the bank/); await press(/^Write the letter/); await has(/Figures by the program|Written by the program/, 20000)"),
    ("5.9.4 GSTR-3B of December: no cash", "await menu('Reconciliation', 'Tax Returns'); await has(/6\\.1 Payment of tax/); await has(/CGST\\s+900\\.00\\s+900\\.00\\s+0\\.00\\s+0\\.00\\s+0\\.00/); await has(/SGST\\s+900\\.00\\s+900\\.00\\s+0\\.00\\s+0\\.00\\s+0\\.00/)"),
    ("5.9 Every tab opens and every check holds", "for (const p of ['Financial Statements', 'Bank & Loan Reports']) { await menu('Books & Ledger', p); for (const h of [...M().querySelectorAll('.chips a')].map(a => a.getAttribute('href'))) { location.hash = h; await W(900); hasNot(/Invalid Date|undefined|NaN|Does not fit|This part is not/); } } await menu('Reconciliation', 'Tax Returns'); for (const h of [...M().querySelectorAll('.chips a')].map(a => a.getAttribute('href'))) { location.hash = h; await W(900); hasNot(/Invalid Date|undefined|NaN|Does not fit|This part is not/); }"),
    ("5.9.5 CSV and Excel of each", "const s = await (await fetch('/api/ledger/v1/state')).json(); for (const k of Object.keys(s.reports)) for (const f of ['csv', 'xlsx']) if (!(await get(`/api/ledger/v1/reports/${k}/${f}?period=${s.periods[0]}`)).length) throw new Error(k + f)"),
    ("1.2 Accuracy Results", "await menu('System Settings', 'Accuracy Results'); for (const x of [/Track 1/, /Track 2/, /Track 3/, /Track 4/, /0 of 312/]) await has(x); location.hash = '#/results/track-3'; await has(/python track3\\/evaluate\\.py/); location.hash = '#/results/track-3/cases'; await has(/Wrong invoice approved\\s*2/)"),
    ("1.2 The same results without a login", "await leave(); location.hash = '#/results/track-4/cases'; await until(() => /A wrong value taken as sure\\s*4/.test(document.getElementById('front').innerText)); const r = await fetch('/api/trucks/v1/records', {headers: {'x-suite': '1'}}); if (r.status !== 401) throw new Error('open without a login: ' + r.status); location.hash = '#/'; await until(() => document.querySelector('#front .first')); await enter(/^Enter the demo$/)"),
]
MORE = [
    ("The sample archive", "await menu('Live Archive', 'Document Library'); await press(/^Add the sample archive/); await W(3000)"),
    ("5.3 Vehicle numbers differ", "await menu('Truck Tracking', 'Manual Gate Clearance'); await sample('Vehicle numbers differ'); await has(/RJ17BJ4605/); await has(/RJ17BJ1605/); await has(/hold/i)"),
    ("5.3 Another truck at the gate", "await menu('Truck Tracking', 'Manual Gate Clearance'); await sample('Another truck at the gate'); await has(/MH19DA2271/); await has(/MH19DA2278/)"),
    ("5.3 E-way bill ended on the way", "await menu('Truck Tracking', 'Manual Gate Clearance'); await sample('E-way bill ended on the way'); await has(/11 December/); await has(/12 December/)"),
    ("5.3 A value is covered: a person decides, no value can be typed over", "await menu('Truck Tracking', 'Manual Gate Clearance'); await sample('A value is covered'); await has(/struck out, smudged or covered/); await has(/none can be changed/)"),
    ("5.4 Round-off too large", "await menu('Invoices & Payments', 'Invoice Verification'); await sample('Round-off too large'); await has(/3\\.16/); await has(/1 rupee/)"),
    ("5.4 No supplier GSTIN", "await menu('Invoices & Payments', 'Invoice Verification'); await sample('No supplier GSTIN'); await has(/supplier GSTIN could not be read/i)"),
    ("5.5 Only a supplier bill: the value in doubt", "await menu('', 'Dashboard'); await press(/^New purchase/); await has(/I only have a supplier bill/); await sample('Supplier GSTIN is not valid'); await has(/Matches the bill/); if ([...M().querySelectorAll('button')].filter(b => /^Matches the bill$/.test(b.innerText.trim())).length !== 1) throw new Error('more than one value is asked for')"),
    ("5.5 The register, filled by a bill without a doubt: in Hindi, CSV, Tally, a question", "await menu('', 'Dashboard'); await press(/^New purchase/); await sample('Too late for tax credit'); await press(/^Put in the books, credit on hold/); await menu('Books & Ledger', 'Purchase Register'); await until(() => btn(/^हिन्दी/, books())); await press(/^हिन्दी/, books()); await until(() => /[\\u0900-\\u097f]{3}/.test(books().body.innerText.replace('हिन्दी', ''))); await press(/^English/, books()); await until(() => btn(/Tally: 1/, books())); await until(() => btn(/CSV/, books())); const q = books().querySelector('input[type=text], input:not([type])'); put_(q, 'How many bills are above 20,000 rupees?'); await press(/^Ask$/, books()); await has(/calculated/i, 15000); window.ASKED = text().slice(-900); for (const x of [/CSV/, /Tally: 1/, /Tally: 2/]) if (!(await get(btn(x, books()).href)).length) throw new Error('empty ' + x);"),
    *[(f"5.6 Ask Patram: {q[:46]}", f"await menu('Live Archive', 'Ask Patram'); const q = {json.dumps(q)}; const i = await until(() => M().querySelector('textarea, input[type=text], input[type=search], input:not([type])')); put_(i, q); await press(/^Ask/); await has({a}, 20000)")
      for q, a in (("What is the present fee for an income certificate?", "/45/"), ("What percentage of all girls trained in athletics?", "/30\\.1/"), ("What is the fee for a birth certificate at the service counter?", "/not (in|found)|no answer|nothing/i"))],
    ("5.6 The Hindi question", "await menu('Live Archive', 'Ask Patram'); const b = await until(() => [...M().querySelectorAll('button')].find(b => /मछली|लाइसेंस|अनुज्ञ/.test(b.innerText))); b.click(); await has(/2,?500/, 20000); await has(/FSH\\/03\\/2026/)"),
    ("5.7.2 Search while typing, with a mistake", "await menu('Live Archive', 'Document Library'); const q = document.getElementById('find'); put_(q, 'damaged 48 hours'); await has(/page 3 of 3/i); put_(q, 'fastners'); await has(/fasteners/)"),
    ("5.7.3 A question to the contract", "put_(document.getElementById('find'), 'What credit does the seller give for each full week of a late delivery?'); await press(/^Ask Patram/); await has(/per ?cent|%/, 20000); await has(/contract/i)"),
    ("5.7.4 The invoice passes, the memo stops it: 2,494.00 too much", "await menu('', 'Dashboard'); await press(/^New purchase/); await sample('Asks for another bank account'); await has(/Approve: invoice is in order/i); await has(/Price too high/, 40000); for (const x of [/2,512\\.35/, /2,450\\.00/, /2,494\\.00/]) await has(x)"),
    ("5.7.6 The trips are filed by themselves", "await menu('Live Archive', 'Document Library'); put_(document.getElementById('find'), ''); await press(/^Suppliers/); await press(/27ZZZFX4208G6ZD/); await press(/^Trips/); await press(/^2026-12/); await has(/SYN_26-27_2991/)"),
]
MEMO = [
    ("5.7 memo 1: no price paper, nothing wrong", "await menu('', 'Dashboard'); await press(/^New purchase/); await sample('Asks for another bank account'); await has(/Approve: invoice is in order/i); await W(4000); hasNot(/Price too high/)"),
    ("5.7 memo 2: search email and drives too", "await menu('Live Archive', 'Document Library'); put_(document.getElementById('find'), 'price steel fasteners'); await press(/^Search email and drives too/); await has(/memo/i, 20000); await press(/^Put into the archive/); await W(3000)"),
    ("5.7 memo 3: the invoice does not fit", "for (let k = 0; k < 20; k++) { await menu('Live Archive', 'Document Library'); put_(document.getElementById('find'), ''); await W(1200); if (/2,512\\.35|too high/i.test(text())) break; } await has(/too high/i)"),
    ("5.7 memo 4: the rate card of the office folder", "put_(document.getElementById('find'), 'What does Narmada Roadlines charge for each hour of waiting?'); await press(/^Ask Patram/); await until(() => btn(/^Put into the archive/), 25000); await press(/^Put into the archive/); await W(4000); await menu('Live Archive', 'Document Library'); put_(document.getElementById('find'), 'What does Narmada Roadlines charge for each hour of waiting?'); await press(/^Ask Patram/); await has(/425/, 25000)"),
]
ORDER = [
    ("2 a copied mail is filed by itself", "await menu('', 'POs & Contracts'); await press(/^Use sample mail/); await until(() => [...M().querySelectorAll('td')].some(t => /PO\\/26-27\\/0418/.test(t.innerText)), 30000); await menu('', 'Dashboard'); await has(/Confirm the order that Patram read/, 30000); await menu('', 'POs & Contracts'); [...M().querySelectorAll('td a')][0].click(); await has(/as a copy of the mail to sales@konkan-supplies.example/, 30000); await press(/^Do not use this paper/)"),
    ("2 the table of all orders and its filter", "await until(() => btn(/^All POs & Contracts/)); await press(/^All POs & Contracts/); await has(/1 of 1 shown/); await has(/ravi@tapti-wholesale.example/); const by = t => [...M().querySelectorAll('.filter label')].find(l => l.innerText.startsWith(t)).querySelector('select'); put_(by('Came by'), 'api'); await has(/0 of 1 shown/); put_(by('Came by'), 'email'); await has(/1 of 1 shown/); await press(/^Show all/)"),
    ("2 the sample order is read", "await menu('', 'POs & Contracts'); await has(/Start a Purchase Order/); await press(/^Use sample/); await until(() => btn(/^Yes, this is right/), 30000); same(box_('PO number').value, 'PO/26-27/0418'); same(box_('Order total').value, '312807.62')"),
    ("2 one time, and a packing list is asked for", "for (const t of ['Packing list']) [...M().querySelectorAll('label.tick')].find(l => l.innerText.trim() === t).click(); [...M().querySelectorAll('label.choice')].find(l => /^One time use only/.test(l.innerText)).click(); await press(/^Yes, this is right/); await until(() => document.querySelector('dialog.sendbox'))"),
    ("2 another vendor gets nothing", "document.querySelector('dialog.sendbox').close(); await fetch('/api/payments/v1/vendors', {method: 'POST', headers: {'x-suite': '1', 'content-type': 'application/json'}, body: JSON.stringify({kind: 'goods', name: 'Narmada Traders', gstin: '29ZZZFA7772D2ZN', emails: ['sales@narmada.example'], contact: '', phone: '', note: ''})}); await press(/^Send to the vendor/); const d = await until(() => document.querySelector('dialog.sendbox')), s = d.querySelector('select'); put_(s, [...s.options].find(o => /Narmada/.test(o.text)).value); await press(/^Yes, send it by mail/, d); await until(() => /It was not sent/.test(d.innerText)); await press(/^Manually sent/, d); await has(/Marked as sent by hand/)"),
    ("2 the packing list is missing", "await menu('Truck Tracking', 'Manual Gate Clearance'); await sample('Papers agree'); await press(/^Check its invoice/); await has(/Still missing: Packing list/, 30000); await has(/On hold/)"),
    ("2 the second truck of a one-time order", "await menu('Truck Tracking', 'Manual Gate Clearance'); await sample('Papers agree'); await has(/These papers were used before/); put_([...M().querySelectorAll('input')].find(i => i.offsetParent && /^Reason, kept/.test(i.placeholder)), 'The second half of the delivery'); await press(/^Receive the goods/); await press(/^Check its invoice/); await has(/for one delivery only, and TX-000001/, 30000)"),
    ("2 a new order from a sample format", "await menu('', 'POs & Contracts'); await press(/^Create a new PO/); await has(/Your own format/); await press(/^Use sample/); await until(() => /Material Description/i.test(text()), 30000); await has(/Purchase Order Number/)"),
]
SHORT = [
    ("5.3 and the days work: the papers come in", "await press(/^Check the mail now/); await W(5000); await menu('Truck Tracking', 'Document Inbox'); await has(/MH19DA2278/)"),
    ("5.3 and the days work: GO", "await menu('Truck Tracking', 'Manual Gate Clearance'); await sample('With a picture of the truck'); for (const x of [/Patram read/i, /The program/i, /Answer/i]) await has(x); window.GO = location.hash"),
    ("5.3 and the days work: HOLD", "await menu('Truck Tracking', 'Manual Gate Clearance'); await sample('Another truck at the gate'); await has(/MH19DA2271/); await has(/MH19DA2278/)"),
    ("5.3 and the days work: PERSON", "await menu('Truck Tracking', 'Manual Gate Clearance'); await sample('A value is covered'); await has(/none can be changed/)"),
    ("5.3 and the days work: GO goes on to the sandbox", "location.hash = window.GO; await W(1500); await press(/^Check its invoice/); await press(/^Add to the books/); await until(() => btn(/^Prepare the payment|^Put in the books/), 30000)"),
    ("1 Every page of the menu opens", "for (const [g, pages] of MENU_IN_TEXT) for (const p of pages) { await menu(g, p);  hasNot(/This part is not available|Invalid Date|undefined|NaN/); if (!text().trim()) throw new Error(p + ' is empty'); }"),
]
TOURS = {"main": MAIN, "more": MORE, "memo": MEMO, "order": ORDER, "short": SHORT}


def up(url: str) -> bytes:
    for _ in range(240):
        try:
            return urllib.request.urlopen(url, timeout=2).read()
        except OSError:
            time.sleep(0.5)
    raise SystemExit("does not answer: " + url)


def journal(folder: Path) -> list[tuple[str, str]]:
    """The journal that these clicks wrote, against Beancount and against the second calculation of the forms."""
    sys.path.insert(0, str(ROOT / "track4"))
    import crosscheck
    import crosscheck_tax

    v, out = crosscheck.from_db(str(next(folder.rglob("ledger.db")))), []
    for name, check in (("Beancount", crosscheck.compare), ("the second calculation of the tax and bank forms", crosscheck_tax.compare)):
        try:
            n, wrong = check(v, date(2026, 12, 18))
        except ImportError:
            print("skip  main   beancount is not installed")
            continue
        print(f"{'FAIL' if wrong else 'ok  '} main   the journal of these clicks, {len(v)} entries: {n if isinstance(n, int) else sum(n.values())} figures against {name}", *wrong[:5], sep="\n       ")
        out += [(name, w) for w in wrong]
    return out


async def tour(which: str, shots: Path | None) -> list[tuple[str, str]]:
    import websockets

    port, bad = PORTS[which], []
    for p in (port, port + 20):  # never click in an application that somebody else is using
        with socket.socket() as s:
            if s.connect_ex(("127.0.0.1", p)) == 0:
                raise SystemExit(f"port {p} is in use; close the program on it first")
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        quiet = {"stdout": subprocess.DEVNULL, "stderr": subprocess.DEVNULL}
        server = subprocess.Popen([sys.executable, str(ROOT / "suite" / "run.py"), "--mode", "demo", "--data", tmp + "/data", "--port", str(port)], cwd=ROOT, env={**os.environ, "PYTHONUTF8": "1"}, start_new_session=True, **quiet)
        chrome = subprocess.Popen([CHROME, "--headless=new", f"--remote-debugging-port={port + 20}", f"--user-data-dir={tmp}/chrome", "--no-first-run", "--window-size=1280,860", "about:blank"], **quiet)
        try:
            await asyncio.to_thread(up, f"http://127.0.0.1:{port}/")
            pages = json.loads(await asyncio.to_thread(up, f"http://127.0.0.1:{port + 20}/json"))
            async with websockets.connect(next(p for p in pages if p["type"] == "page")["webSocketDebuggerUrl"], max_size=2**27) as ws:
                n = 0

                async def cmd(method: str, **params) -> dict:
                    nonlocal n
                    n += 1
                    await ws.send(json.dumps({"id": n, "method": method, "params": params}))
                    while (r := json.loads(await ws.recv())).get("id") != n:
                        if r.get("method") == "Runtime.exceptionThrown":
                            bad.append(("error in the page", r["params"]["exceptionDetails"].get("exception", {}).get("description", "")[:200]))
                    return r.get("result", r)

                async def js(code: str) -> str:
                    r = await cmd("Runtime.evaluate", expression="(async () => {" + code + "})()", awaitPromise=True, returnByValue=True)
                    return r["exceptionDetails"]["exception"].get("description", "?").splitlines()[0] if "exceptionDetails" in r else ""

                await cmd("Runtime.enable")
                await cmd("Emulation.setDeviceMetricsOverride", width=1280, height=860, deviceScaleFactor=1, mobile=False)
                await cmd("Page.navigate", url=f"http://127.0.0.1:{port}/")
                await asyncio.sleep(3)
                k = 0
                start = [("Enter the demo as root", HELP + f"window.MENU_IN_TEXT = {json.dumps(menu_in_text())}; window.TRUCK_PAGES = ['Customer Billing', 'General Ledger', 'Financial Statements', 'Journal Entry']; await enter(/^Enter the demo$/)")]
                for name, code in start + TOURS[which]:
                    t, why = time.time(), await js(code)
                    print(f"{'FAIL' if why else 'ok  '} {which:5} {time.time() - t:5.1f} s  {name}" + (f"\n       {why}" if why else ""), flush=True)
                    if why:
                        bad.append((name, why))
                    if shots:
                        await cmd("Runtime.evaluate", expression="document.getElementById('toast').classList.remove('on')")
                        k += 1
                        (shots / f"{which}_{k:02d}{'_FAIL' if why else ''}.png").write_bytes(base64.b64decode((await cmd("Page.captureScreenshot", format="png"))["data"]))
                        if why:
                            page = await cmd("Runtime.evaluate", expression="location.hash + '\\n' + text()", returnByValue=True)
                            (shots / f"{which}_{k:02d}_FAIL.txt").write_text(name + "\n" + str(page.get("result", {}).get("value")), encoding="utf-8")
            if which == "main":
                bad += journal(Path(tmp))
        finally:
            for p in (server, chrome):
                if sys.platform == "win32":
                    subprocess.run(["taskkill", "/PID", str(p.pid), "/T", "/F"], capture_output=True, check=False)
                else:
                    p.terminate()
            time.sleep(1)
    return bad


async def main() -> None:
    names = [x for x in sys.argv[1:] if x in TOURS] or list(TOURS)
    shots = next((Path(x) for x in sys.argv[1:] if x not in TOURS), None)  # a folder: a picture after every step, and the text of the page where one failed
    if any(x.startswith("-") for x in sys.argv[1:]):
        raise SystemExit(__doc__)
    if not CHROME:
        raise SystemExit("Google Chrome was not found; give its path in CHROME")
    if shots:
        shots.mkdir(exist_ok=True, parents=True)
    got = [await tour(n, shots) for n in names]  # one after another: each starts an application of its own
    steps, bad = sum(len(TOURS[n]) + 1 for n in names), sum(map(len, got))
    print(f"\n{steps - bad} of {steps} steps as written")
    sys.exit(bool(bad))


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    asyncio.run(main())
