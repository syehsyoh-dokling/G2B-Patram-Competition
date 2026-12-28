"use strict";
// The page is what joins the modules. One purchase is one transaction: truck papers -> invoice check -> purchase books -> payment, and questions to
// the library beside it. The page carries a paper from one module to the next and writes the link (transaction ID, module, record number)
// to the transactions table. The modules do not know each other. The page of one purchase is in trip.js, the cards of its steps in steps.js, the first page in front.js, the dashboard and the groups of the menu in dashboard.js, papers in and the pages of work in home.js, the gate camera in camera.js, go-ahead and arrivals in arrivals.js, the archive in archive.js and documents.js, the accounts in ledger.js, the transport and its payment in freight.js, the settings in settings.js.

const LINE = ["trucks", "invoices", "books", "payments"];
const MODULES = {
  trucks: {name: "Gate", start: "A truck has arrived", hint: "Tax invoice, e-way bill and lorry receipt, in this order: one PDF or three pictures. Add a picture of the truck as the last file, and its number plate is compared with the papers.", many: true,
    say: {GO: ["ok", "Go: goods may be received"], HOLD: ["stop", "Hold: papers are not in order"], PERSON: ["person", "A person must look"]},
    choose: [["GO", "Receive the goods"], ["HOLD", "Hold the truck"]], you: "Look at the truck papers and decide.", nextText: "Check its invoice"},
  invoices: {name: "Check", start: "I only have the invoice", hint: "One GST invoice, as a picture or a PDF with one page.",
    say: {APPROVE: ["ok", "Approve: invoice is in order"], FLAG: ["stop", "Flag: has an error"], REVIEW: ["person", "A person must look"], REJECT: ["stop", "Rejected"]},
    choose: [["APPROVE", "Approve"], ["REJECT", "Reject"]], you: "Look at the invoice and decide.", nextText: "Add to the books"},
  books: {name: "Books", start: "I only have a supplier bill", hint: "One supplier bill as a picture.", nextText: "Prepare the payment"},
  payments: {name: "Pay"},
  transport: {name: "Pay the transport"},  // the second payment of a purchase; a record of the module payments too
  library: {name: "Ask", say: {ANSWER: ["ok", "Answered"], "NOT FOUND": ["ok", "Not in the library"]}},
};
const WORD = {running: "Reading", ok: "OK", person: "Needs a person", stop: "On hold", failed: "Failed"};
const REMOVED = "Removed in the module";
const GROUPS = {you: "Needs you", next: "Ready for the next step", held: "On hold", running: "In progress", done: "Finished"};
const main = document.getElementById("main");
let timer = 0, samples = [], showing = 0, TEXT = null, TODAY = "", FIXED = "", MODE = "", FRONT = {};

function el(tag, attrs, ...kids) {
  const e = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs || {})) {
    if (k.startsWith("on")) e.addEventListener(k.slice(2), v);
    else if (k === "style") e.style.cssText = v;  // the security policy of the page blocks style as an attribute
    else if (v === true) e.setAttribute(k, "");
    else if (v !== false && v != null) e.setAttribute(k, v);
  }
  e.append(...kids.flat(9).filter(k => k != null && k !== false && k !== ""));
  return e;
}
function toast(text) {
  const t = document.getElementById("toast");
  t.textContent = text; t.classList.add("on");
  clearTimeout(t.timer); t.timer = setTimeout(() => t.classList.remove("on"), 5000);
}
async function call(path, body) {
  const books = path.startsWith("books/"), o = {headers: {}};
  if (body !== undefined) {
    o.method = "POST"; o.headers[books ? "x-bills" : "x-suite"] = "1";
    if (body instanceof FormData) o.body = body;
    else { o.headers["content-type"] = "application/json"; o.body = JSON.stringify(body); }
  }
  const r = await fetch("/" + (books ? path : "api/" + path), o), j = await r.json().catch(() => ({}));
  if (r.ok) return j;
  if (r.status === 401 && path !== "login" && FRONT.who) { open(); throw new Error("Please log in again"); }  // the session has ended
  const why = typeof j.detail === "string" ? j.detail : "The module did not accept this";
  const text = {not_an_image: "This file is not a picture that can be read", demo_only: "The demo has saved answers for the samples only", "not in the demo": "The demo has saved answers for the examples only"};
  throw Object.assign(new Error(text[why] || (books && TEXT && TEXT.error[why]) || why), {status: r.status});
}
const guarded = f => async ev => {
  const b = ev && ev.currentTarget instanceof HTMLButtonElement ? ev.currentTarget : null;
  if (ev) ev.preventDefault();
  if (b) b.disabled = true;
  try { await f(ev); } catch (e) { toast(e.message); } finally { if (b) b.disabled = false; }
};

// ---------- a question to Patram ----------
// Reading can take a minute. Nothing else may wait for it: only the line in the common table is written under the lock.
async function askPatram(question, txn, folder) {
  const r = await call("library/v1/records", {question, ...(folder ? {folder} : {})});
  await once(() => join(txn || null, "library", r.id, txn ? "question" : question)).catch(e => { if (e.status !== 409) throw e; });  // 409: the page beside this one has joined it already
  return r;
}
function asking(question) {  // what stands on the page until the answer is there
  const s = el("span", {}, "0"), begin = Date.now(), box = el("article", {class: "step", role: "status"}, el("h3", {}, question), el("div", {}, el("p", {class: "answer"}, "Patram reads the pages…"), el("p", {class: "muted"}, s, " seconds. It can take up to a minute; you may go on with other work.")));
  const t = setInterval(() => { if (!box.isConnected) return clearInterval(t); s.textContent = Math.round((Date.now() - begin) / 1000); }, 1000);
  return box;
}
const PLATE = /\b[A-Z]{2}[ -]?\d{1,2}[ -]?[A-Z]{1,3}[ -]?\d{4}\b/i;  // only a first look; the server decides whether the question is about a truck
function truckCard(question, x) {
  const out = (href, text) => el("a", {href, target: "_blank", rel: "noreferrer"}, text);
  return el("article", {class: "step"}, el("h3", {}, question), el("div", {}, el("p", {class: "answer"}, x.text), by(x.by),
    x.purchases.length ? el("ul", {class: "plain"}, x.purchases.map(p => el("li", {}, el("a", {href: "#/tx/" + p.txn}, p.txn), ` ${[p.vendor || p.gstin, p.invoice, p.stand].filter(Boolean).join(", ")}`))) : "",
    x.gate.length ? el("p", {}, "At the gate: ", x.gate.map(g => `${clock(g.at)} (${g.result})`).join("; ")) : "",
    x.pages.map(p => el("p", {}, out(`/api/library/v1/pages/D${p.id}-${p.page}`, `${p.name}, page ${p.page}`))),
    x.public.map(p => el("p", {}, out(p.url, p.title), ` ${[p.site, p.date && date(p.date)].filter(Boolean).join(", ")}. ${p.text}`)),
    el("details", {open: !x.known}, el("summary", {}, "Look outside G2B"), el("p", {class: "muted"}, "G2B does not follow trucks on the road. These public sites open in a new tab with this number; some ask for a sign-in or a picture puzzle."),
      el("ul", {}, x.links.map(l => el("li", {}, out(l.url, l.what)))),
      el("p", {}, "Found a report? Give its link in the ", el("a", {href: "#/archive"}, "Document Library"), " under “News about a truck”: Patram reads it, and every truck with this number gets a note."))));
}
const refused = (question, e) => el("article", {class: "step", role: "alert"}, el("h3", {}, question), el("div", {}, el("p", {class: "answer"}, "No answer"), el("p", {}, e.message)));

// ---------- modules and the table that joins them ----------
// A record exists a moment before its link. One lock for all tabs of this browser keeps sync() from taking it for a lost one.
const once = f => navigator.locks ? navigator.locks.request("patram-papers", f) : f();

async function send(module, files, more) {  // more: the day a truck came to the gate, or the values of a bill to pay
  const f = new FormData();
  for (const [k, v] of Object.entries(more || {})) if (v) f.append(k, v);
  files.forEach(([blob, name]) => f.append("files", blob, name));
  if (module !== "books") return (await call(module + "/v1/records", f)).id;
  const r = await call("books/api/bills", f);
  if (!r.ids.length) throw new Error("This file is not a picture that can be read");
  return r.ids[0];
}
const join = (txn, module, record_id, title) => call(txn ? `transactions/v1/transactions/${txn}/links` : "transactions/v1/transactions", {module, record_id, title: (title || "").slice(0, 200)});

function judge(module, r) {
  if (module === "books") {
    const s = {queued: "running", reading: "running", review: "person", done: "ok", failed: "failed"}[r.state] || "stop";
    const hold = r.itc === "blocked", doubt = (r.doubt || []).length;
    return [s, {running: "", person: r.duplicate ? "Looks like a bill entered twice" : doubt ? `${doubt} value${doubt > 1 ? "s" : ""} to confirm` : hold ? "Tax credit on hold: confirm the entry" : "Confirm the entry",
      ok: hold ? "In the books, tax credit on hold" : "In the books", failed: r.error === "demo_only" ? "Not in the demo" : "Could not be read", stop: REMOVED}[s]];
  }
  if (r.state === "failed") return ["failed", r.error];
  if (["payments", "transport"].includes(module) && !["queued", "running", "new"].includes(r.state)) {
    const x = r.result, by = x.due ? ` by ${date(x.due)}` : "";
    return {approved: ["person", "Approved: pay at the bank" + by], paying: ["running", "On its way to the bank"], paid: ["ok", r.auto ? "Paid automatically (sandbox)" : r.transfer ? "Paid (sandbox)" : "Paid"], returned: ["person", "The bank sent the money back"], rejected: ["stop", "Not to be paid"]}[r.state]
      || {READY: ["person", "Approve the payment" + by], HOLD: ["stop", "Hold: do not pay"], PERSON: ["person", "Check before paying" + by]}[x.outcome];
  }
  if (r.state !== "ready") return ["running", ""];
  if (r.arrived === "ahead" && (r.decision || r.outcome) === "GO") return ["ok", "Go-ahead given: the truck may drive"];
  const [s, text] = MODULES[module].say[r.decision || r.outcome];
  return [s, r.decision ? text + " (decided by a person)" : text];
}
const home = m => m === "transport" ? "payments" : m;  // the module that keeps the record
async function note(link, r) {  // the newest state of a record, written to the table
  const [status, summary] = r.state === "removed" ? ["stop", REMOVED] : judge(link.module, r);
  if (status === link.status && summary === (link.summary || "")) return;
  Object.assign(link, {status, summary});  // the page shows it at once
  await call("transactions/v1/status", {module: link.module, record_id: link.record_id, status, summary});
}
async function record(link) {
  let r;
  try { r = await call(link.module === "books" ? "books/api/bills/" + link.record_id : `${home(link.module)}/v1/records/${link.record_id}`); }
  catch (e) {
    if (e.status !== 404) return null;  // the module is not running: keep the last known status
    r = {state: "removed"};
  }
  await note(link, r);
  return r;
}

// Every record of every module belongs to a transaction, also a bill added on the books page or a question asked on the library page.
const sync = () => once(async () => {
  const lists = {}, get = (m, p, pick) => p.then(x => { lists[m] = pick(x); }, () => { lists[m] = null; });
  await Promise.all([...["trucks", "invoices", "payments", "library"].map(m => get(m, call(m + "/v1/records"), x => x)), get("books", call("books/api/state"), x => x.bills)]);
  const freight = r => r.bill.kind === "freight";
  if (lists.payments) { lists.transport = lists.payments.filter(freight); lists.payments = lists.payments.filter(r => !freight(r)); }
  let list = await call("transactions/v1/transactions");
  const have = new Set(list.flatMap(t => t.links).map(l => l.module + l.record_id)), lost = [];
  for (const [m, rows] of Object.entries(lists)) for (const r of rows || []) if (!have.has(m + r.id)) lost.push([m, r]);
  lost.sort((a, b) => a[0] === b[0] ? a[1].id - b[1].id : (a[1].created || "") < (b[1].created || "") ? -1 : 1);
  for (const [m, r] of lost) await join(m === "transport" ? r.bill.txn : null, m, r.id, r.name).catch(e => { if (e.status !== 409) throw e; });
  if (lost.length) list = await call("transactions/v1/transactions");
  const notes = [];
  for (const l of list.flatMap(t => t.links)) {
    const rows = lists[l.module], r = rows && rows.find(x => x.id === l.record_id);
    const was = l.status + l.summary, sent = r ? note(l, r) : rows && l.module === "books" ? note(l, {state: "removed"}) : null;
    if (sent) { sent.catch(() => {}); if (l.status + l.summary !== was) notes.push(sent); }
  }
  if (notes.length <= 24) await Promise.all(notes);  // after another program brought hundreds of papers, the page does not wait for the table
  tally(list);
  return list;
});

// Where a purchase stands: its furthest step, what comes after it, and who has to act. null: only questions to the library.
function where(links) {
  const own = links.filter(l => LINE.includes(l.module));
  if (!own.length) return null;
  const at = Math.max(...own.map(l => LINE.indexOf(l.module))), link = own.filter(l => l.module === LINE[at]).at(-1), next = link.status === "ok" ? LINE[at + 1] : undefined;
  const group = link.status === "stop" ? (link.summary === REMOVED ? "done" : "held") : {running: "running", person: "you", failed: "you", ok: next ? "next" : "done"}[link.status];
  const m = MODULES[link.module];
  const todo = group === "next" ? m.nextText : link.status === "failed" ? "Try again or use other papers" : link.status === "person" ? (m.you || link.summary) : link.summary || WORD[link.status];
  return {at, link, next, group, todo};
}

// Purchases that do not keep to their order: the payment waits, so no list may call them ready.
async function orderHolds() {
  const all = await call("orders/v1/deliveries").catch(() => []);
  return new Map(all.filter(d => d.stop).map(d => [d.txn, d.why[0]]));
}

async function begin(module, files, arrived) {
  const rows = await once(async () => join(null, module, await send(module, files, {arrived}), files[0][1]));
  location.hash = "#/tx/" + rows[0].txn_id;
  return rows[0].txn_id;
}
async function toPay(txn, link) {  // what the books know about this bill, and how the purchase came here
  const v = (await call("books/api/bills/" + link.record_id)).values, links = await call("transactions/v1/transactions/" + txn), last = m => links.filter(l => l.module === m).at(-1);
  const truck = last("trucks"), came = truck && (await call("trucks/v1/records/" + truck.record_id)).arrived, arrived = came === "ahead" ? null : came;
  if (came === "ahead") throw Object.assign(new Error("The truck has not come yet. The payment follows when the gate has seen it"), {wait: true});
  if (!arrived && !v.invoice_date) throw new Error("The bill has no date: complete it in the books first");
  const po = await call("po/" + txn);  // the server asks the same once more before it lets the payment in
  if (po.txn && !po.ready && (po.order || po.needed)) throw Object.assign(new Error("Still being compared with its purchase order"), {wait: true, status: 425});
  if (po.stop) throw new Error(po.why[0]);
  return {order: po.order ? po.order.number : null, by_hand: !!po.txn && !po.auto, supplier_name: v.supplier_name, supplier_gstin: v.supplier_gstin, invoice_number: v.invoice_number, invoice_date: v.invoice_date, grand_total: v.grand_total == null ? null : Number(v.grand_total),
    accepted_on: arrived || v.invoice_date, accepted_from: arrived ? "arrival" : "invoice", steps: Object.fromEntries(LINE.slice(0, 3).filter(last).map(m => [m, last(m).status]))};
}
async function carryOn(txn, link, next) {
  await once(async () => {
    if ((await call("transactions/v1/transactions/" + txn)).some(l => l.module === next)) return;  // done in another tab
    const page = await fetch(link.module === "books" ? `/books/api/bills/${link.record_id}/image` : `/api/${link.module}/v1/records/${link.record_id}/pages/1`);  // page 1 of the truck papers is the tax invoice
    if (!page.ok) throw new Error("The page is missing");
    const more = next === "payments" ? {bill: JSON.stringify(await toPay(txn, link))} : {};
    await join(txn, next, await send(next, [[await page.blob(), `${txn}.jpg`]], next === "payments" ? {...more, txn} : more), "from " + MODULES[link.module].name);
  });
  draw();
}

// The comparison with the prices and the order may still run when a person clicks: the click waits for it, a minute and a half at most.
async function patient(f) {
  for (let k = 0; ; k++) {
    try { return await f(); } catch (e) { if (e.status !== 425 || k > 44) throw e; toast("Still being compared with the agreed prices. It goes on by itself"); }
    await new Promise(r => setTimeout(r, 2000));
  }
}

// With automatic payment on, a purchase that passed a step goes to the next one without a click. Every step still judges for itself.
const tried = new Set();
async function onward(txn, at) {
  const key = at && at.next && txn + at.link.module + at.link.record_id;
  if (!key || at.group !== "next" || tried.has(key)) return;
  const rule = await call("payments/v1/auto").catch(() => null);
  if (!rule || !rule.on) return;
  tried.add(key);
  await carryOn(txn, at.link, at.next).catch(e => { if (e.wait || e.status === 425) tried.delete(key); else toast(e.message); });
}

// ---------- parts used on several pages ----------
const ours = at => FIXED && at.length > 10 && at.slice(0, 10) > FIXED ? FIXED + at.slice(10) : at;  // what happened in a sample company happened on its own day
const clock = at => ours(at).replace("T", " ");
const date = d => new Date(ours(d).slice(0, 10) + "T00:00").toLocaleDateString("en-GB", {day: "numeric", month: "long", year: "numeric"});
const badge = (s, text) => el("span", {class: "badge " + s}, text || WORD[s]);

function picker(module, text, quiet, use) {
  const m = MODULES[module], file = el("input", {type: "file", multiple: m.many, accept: module === "books" ? "image/*" : "image/*,application/pdf", "aria-label": `${text}: ${m.name}`,
    onchange: guarded(async () => { if (file.files.length) await use([...file.files].map(f => [f, f.name])); })});
  return el("label", {class: "button" + (quiet ? " quiet" : "")}, text, file);
}

function starter(module, i, only) {  // only: just the samples, where another form takes the real papers
  const m = MODULES[module], mine = samples.filter(s => s.module === module);
  const pick = el("select", {"aria-label": "Sample for " + m.name}, mine.map((s, k) => el("option", {value: k}, s.title)));
  const day = module === "trucks" && el("input", {type: "date", value: TODAY, max: TODAY, "aria-label": "Day of arrival"});
  return el("section", {class: "card"}, el("h2", {}, only ? "Try the gate with sample papers" : m.start), el("p", {class: "muted"}, only ? "The papers of one truck are compared at once, without the inbox." : `Starts at step ${i + 1}, ${m.name}. ${m.hint}`),
    only ? null : [day ? el("label", {class: "row"}, "Day of arrival", day) : null, el("div", {class: "row"}, picker(module, "Choose files", false, files => begin(module, files, day && day.value)))],
    mine.length ? el("div", {class: "row"}, pick, el("button", {class: "quiet", onclick: guarded(async () => {
      const s = mine[pick.value], r = await fetch("/api/samples/" + s.file);
      if (!r.ok) throw new Error("The sample is missing");
      await begin(module, [[await r.blob(), s.file]], s.arrived);
    })}, "Use sample")) : null,
    mine.length && module === "trucks" && FRONT.who && FRONT.who.email === "visitor" ? el("p", {class: "muted"}, "Everybody shares this demo. If a sample was used before you, G2B notices it and asks a person: papers may bring goods in only once. Purchases that wait for a payment stand under ", el("a", {href: "#/payments"}, "Supplier Payments"), ".") : null);
}
const starters = () => el("div", {class: "cards"}, LINE.slice(0, 3).map((m, i) => starter(m, i)));

function line(links, short) {  // the four steps of a purchase and how far it is
  const at = where(links).at;
  return el("ol", {class: "line"}, LINE.map((m, i) => {
    const l = links.filter(x => x.module === m).at(-1);
    return el("li", {class: l ? l.status : "none"}, el("span", {}, MODULES[m].name), el("small", {}, l ? (!short && l.summary) || WORD[l.status] : i < at ? (short ? "–" : "Not part of this purchase") : short ? "" : "Not started"));
  }));
}

// ---------- pages ----------
function pageNew() {
  main.replaceChildren(el("p", {}, el("a", {href: "#/report"}, "All purchases")), el("h1", {}, "New purchase"), el("p", {}, "Start with what you have. The later steps follow from there, under one ID."), starters());
}

async function pageLibrary(turn) {
  const [list, old, examples, menus] = await Promise.all([sync(), call("library/v1/records"), call("library/v1/examples"), call("library/v1/examples/menus").catch(() => [])]);
  if (turn !== showing) return;
  const home = Object.fromEntries(list.flatMap(t => t.links.filter(l => l.module === "library").map(l => [l.record_id, t])));
  const q = el("input", {type: "text", maxlength: "500", placeholder: "A question in English or Hindi", "aria-label": "Question"});
  const now = el("section", {class: "said2"});
  const put = async text => {
    if (!text.trim() || now.dataset.busy) return;
    now.dataset.busy = "1"; now.replaceChildren(asking(text)); window.scrollTo(0, 0);
    try {
      const truck = PLATE.test(text) ? await call("truck", {question: text}) : {};
      if (truck.number) { now.replaceChildren(truckCard(text, truck)); return; }
      await askPatram(text); q.value = ""; if (turn === showing) draw();
    }
    catch (e) { now.replaceChildren(refused(text, e)); }
    finally { delete now.dataset.busy; }
  };
  const ask = ev => { ev.preventDefault(); put(q.value); };
  const others = examples.filter(x => !menus.some(m => m.ask.includes(x)));
  const tryIt = x => el("button", {type: "button", lang: /[\u0900-\u097f]/.test(x) ? "hi" : null, onclick: () => { q.value = x; put(x); }}, x);
  main.replaceChildren(el("h1", {}, "Ask Patram"), el("p", {class: "lead"}, "Every answer names its page; if your ", el("a", {href: "#/archive"}, "archive"), " does not hold it, it says so."),
    el("div", {class: "talk"}, el("div", {}, el("form", {onsubmit: ask}, q, el("button", {}, "Ask")), now,
        old.map(r => el("section", {class: "said2"}, answerCard(r), home[r.id] && where(home[r.id].links) ? el("p", {class: "muted"}, "Asked for the purchase ", el("a", {href: "#/tx/" + home[r.id].txn_id}, home[r.id].txn_id)) : ""))),
      el("aside", {class: "tries"}, el("h2", {}, "Try one of these"),
        menus.length ? menus.map(m => { const a = [...document.querySelectorAll("#nav a")].find(x => x.textContent.trim().startsWith(m.menu)); return el("section", {}, el("h3", {}, a ? el("a", {href: a.getAttribute("href")}, m.menu) : m.menu), m.ask.map(tryIt)); }) : "",
        others.length ? el("section", {}, menus.length ? el("h3", {}, "Other papers") : "", others.map(tryIt)) : "")));
  if (ARCHIVE.ask) { const text = ARCHIVE.ask; ARCHIVE.ask = ""; q.value = text; put(text); }  // it was typed on the dashboard
}

function pageBooks(id) {  // register, export and questions about it; the module's own page
  main.replaceChildren(el("iframe", {src: "/books/" + (/^\d+$/.test(id || "") ? "#bill-" + id : ""), title: "Purchase Register"}));
}

const typing = () => main.contains(document.activeElement) && /^(INPUT|SELECT|TEXTAREA)$/.test(document.activeElement.tagName) || [...main.querySelectorAll("input:not([type=radio]):not([type=checkbox]):not([type=file]), textarea")].some(x => x.value !== x.defaultValue);
const again = () => { timer = setTimeout(() => typing() ? again() : draw(), 2000); };  // never wipe what is being typed

const sees = what => {  // which parts of the menu belong to this account; the server refuses the rest in any case
  const w = FRONT.who || {parts: []};
  return w.root || w.looks || what === "any" || (what === "papers" && w.email === "visitor") || (what === "sells" ? w.parts.some(p => p !== "office") : w.parts.includes(what));
};

async function draw() {
  clearTimeout(timer);
  const turn = ++showing, [, page = "", id] = location.hash.split("/");
  document.body.classList.toggle("wide", page === "books");
  const only = FRONT.who && FRONT.who.pages;  // a role that works on some pages only
  if (only && page !== "tx" && !only.includes(page)) { location.hash = "#/" + only[0]; return; }
  openMenu();
  if (!sees("goods") && ["", "settings"].includes(page)) { location.hash = sees("sells") ? "#/billing" : "#/accounts"; return; }  // the first page of an account without purchases
  if (sees("goods") && !["", "inbox"].includes(page)) call("inbox/v1/items").then(counted, () => {});
  try {
    TEXT = TEXT || await fetch("/books/static/text.json").then(r => r.ok ? r.json() : null).then(x => x && x.en, () => null);
    if (page === "tx" && /^TX-\d+$/.test(id || "")) await pageTransaction(turn, id);
    else if (page === "new") pageNew();
    else if (page === "library") await pageLibrary(turn);
    else if (page === "archive") await pageArchive(turn);
    else if (page === "books") pageBooks(id);
    else if (page === "accounts") await pageLedger(turn, id);
    else if (page === "purchases") location.replace("#/report");  // the old list of purchases
    else if (page === "po") await pageOrders(turn, id);
    else if (page === "inbox") await pageInbox(turn);
    else if (page === "payments") await pagePayments(turn);
    else if (page === "vendors") await pageVendors(turn, id);
    else if (page === "report") await (id === "payments" ? pagePaid(turn) : id === "tax" ? pageTax(turn) : pageReport(turn));
    else if (page === "freight") await pageFreight(turn, id);
    else if (page === "billing") await pageBilling(turn, id);
    else if (page === "camera") await pageCamera(turn);
    else if (page === "passes") await pagePasses(turn);
    else if (page === "arrivals") await pageArrivals(turn);
    else if (page === "gate") await pageWork(turn, "trucks");
    else if (page === "check") await pageWork(turn, "invoices");
    else if (page === "results") await pageResults(turn, id, location.hash.split("/")[3]);
    else if (page === "settings") await pageSettings(turn, id);
    else await pageHome(turn);
  } catch (e) {
    if (turn === showing) main.replaceChildren(el("h1", {}, "This part is not available"), el("p", {}, e.message), el("button", {class: "quiet", onclick: () => draw()}, "Try again"));
  }
}
window.addEventListener("hashchange", () => { if (!FRONT.who) { window.scrollTo(0, 0); if (wantsEvidence()) openEvidence(); else if (!document.querySelector("#front .first")) open(); return; } document.getElementById("nav").classList.remove("on"); main.replaceChildren(); window.scrollTo(0, 0); draw(); });
