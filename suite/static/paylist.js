"use strict";
// The page Payments: how much is open and by when, the payments one by one, and what cannot be paid yet. A payment is decided on the page of its purchase (trip.js, steps.js).

const PAYLIST = {part: "", kind: ""};  // what was chosen on the page; kept while it redraws
const PARTS = {late: ["Late", "The last day has passed"], week: ["Next 7 days", "Today included"], then: ["Later", "Or no last day known"], held: ["On hold", "Do not pay yet"], way: ["At the bank", "Sent, or being read"], paid: ["Paid this month", "None yet"]};

function partOf(r) {  // which part of the page a payment belongs to; "" for one that only the history shows
  const [s] = judge("payments", r), due = r.result && r.result.due;
  if (r.state === "rejected") return "";
  if (r.state === "paid") return r.paid && r.paid.slice(0, 7) === TODAY.slice(0, 7) ? "paid" : "";
  if (s === "running" || s === "stop") return s === "stop" ? "held" : "way";
  return !due || days(due) > 7 ? "then" : days(due) < 0 ? "late" : "week";
}

function payDo(r) {  // the word on the button: what a person does there
  if (r.state === "failed") return "Try again";
  if (r.state === "approved") return "Send the payment";
  if (r.state === "returned") return "Fix and resend";
  if (r.state === "paying" || r.state === "paid" || !r.result) return "Open";
  return {READY: "Review and pay", PERSON: "Check and pay", HOLD: "See why"}[r.result.outcome] || "Open";
}

function payRow(r, txn) {
  const part = partOf(r), [s, text] = judge("payments", r), due = r.result && r.result.due, freight = r.bill.kind === "freight", open = ["late", "week", "then", "held"].includes(part);
  const why = r.state === "returned" && r.transfer && r.transfer.why || r.state === "ready" && r.result && r.result.why[0] || r.state === "paid" && r.reference && "Reference of the bank: " + r.reference || "";
  const day = r.state === "paid" ? ["Paid", date(r.paid)] : !open ? r.state === "paying" ? ["At the bank", "not arrived yet"] : ["Being read", "by Patram"] : due ? [dueText(due), date(due)] : ["No last day", "none is known"];
  const said = r.state === "ready" && r.result ? {READY: "Waits for your approval", PERSON: "Check before paying", HOLD: "On hold"}[r.result.outcome] : (text || WORD[s]).replace(/ by \d.*$/, "");  // the day stands at the left already
  return el("li", {class: "pay p-" + part}, el("div", {class: "when"}, el("strong", {}, day[0]), el("small", {}, day[1])),
    el("div", {class: "payee"}, el("strong", {}, r.bill.supplier_name || "Supplier not known"), el("small", {}, `${freight ? "Transport, receipt" : "Goods, invoice"} ${r.bill.invoice_number || "without a number"}`, txn ? [", ", el("span", {class: "id"}, txn)] : ""), el("p", {}, badge(s, said), why ? el("span", {}, why) : "")),
    el("b", {class: "amount"}, money(r.bill.grand_total)),
    txn ? el("a", {class: "button" + (["late", "week", "then"].includes(part) ? "" : " quiet"), href: "#/tx/" + txn, "aria-label": `${payDo(r)}: ${r.bill.supplier_name || "supplier"}, ${money(r.bill.grand_total)}`, onclick: () => { TRIP.wish = {txn, step: freight ? "transport" : "payments"}; }}, payDo(r)) : "");
}

function ruleCard(rule) {
  if (!rule) return "";
  const change = el("a", {href: "#/settings/payments"}, "Change");
  return el("section", {class: "card"}, el("div", {class: "cardhead"}, el("h2", {}, "Automatic payment"), change), rule.on
    ? [el("p", {}, badge("ok", "On"), ` For bills in order, up to ${money(rule.limit)} each.`), el("meter", {min: "0", max: String(rule.day_limit), value: String(rule.spent_today), "aria-label": "Paid automatically today"}), el("p", {class: "muted"}, `${money(rule.spent_today)} of ${money(rule.day_limit)} used today.`)]
    : el("p", {}, badge("none", "Off"), " A person approves every payment."));
}

function notYet(list, trips, pays, holds) {  // what will become a payment, and what it waits for
  const rows = list.map(t => ({t, at: where(t.links)})).filter(x => x.at && x.at.next === "payments").map(({t}) => [t.txn_id, "payments", "Goods", holds.has(t.txn_id) ? "On hold: " + holds.get(t.txn_id) : "In the books, payment not prepared yet"]);
  for (const j of trips.filter(x => x.truck === "GO" && !(x.payment && pays.some(p => p.id === x.payment)))) {
    const [s, text] = owed(j, pays);
    rows.push([j.txn, "transport", j.read && j.read.transporter || "Transport", (text || WORD[s]) + (j.result && j.result.amount ? ", " + money(j.result.amount) : "")]);
  }
  return el("section", {class: "card"}, el("div", {class: "cardhead"}, el("h2", {}, "Not prepared yet"), el("a", {href: "#/freight"}, "Freight")), rows.length
    ? el("ul", {class: "plain"}, rows.slice(0, 6).map(([txn, step, who, text]) => el("li", {}, el("a", {href: "#/tx/" + txn, onclick: () => { TRIP.wish = {txn, step}; }}, el("strong", {}, text), el("small", {}, `${who}, ${txn}`)))), rows.length > 6 ? el("li", {class: "muted"}, `And ${rows.length - 6} more`) : "")
    : el("p", {class: "muted"}, "No bill and no truck waits for its payment to be prepared."));
}

function paidLately(all, txnOf) {
  const rows = all.filter(r => r.state === "paid" && r.paid).sort((a, b) => a.paid < b.paid ? 1 : -1).slice(0, 6);
  return el("section", {class: "card"}, el("div", {class: "cardhead"}, el("h2", {}, "Paid lately"), el("a", {href: "#/report/payments"}, "All")), rows.length
    ? el("ul", {class: "plain"}, rows.map(r => { const txn = txnOf.get(r.id); return el("li", {}, el("a", {href: txn ? "#/tx/" + txn : "#/report/payments"}, el("strong", {}, money(r.bill.grand_total)), el("small", {}, `${r.bill.supplier_name || "Supplier not known"}, ${date(r.paid)}`))); }))
    : el("p", {class: "muted"}, "No payment was made yet."));
}

async function pagePayments(turn) {
  const [list, all, rule, trips, holds] = await Promise.all([sync(), call("payments/v1/records?limit=0"), call("payments/v1/auto").catch(() => null), call("freight/v1/trips?limit=0").catch(() => []), orderHolds()]);
  if (turn !== showing) return;
  const txnOf = new Map(list.flatMap(t => t.links.filter(l => home(l.module) === "payments").map(l => [l.record_id, t.txn_id])));
  const total = rows => rows.reduce((a, r) => a + Number(r.bill.grand_total || 0), 0), last = r => r.result && r.result.due || "9";
  const road = el("ol", {class: "road", "aria-label": "Payments by day and state"}), box = el("section", {class: "card do-next"}), head = el("h1", {});
  const show = () => {  // only what the choice changes
    const rows = all.filter(r => !PAYLIST.kind || (r.bill.kind === "freight") === (PAYLIST.kind === "freight")), of = part => rows.filter(r => partOf(r) === part), todo = ["late", "week", "then"].flatMap(of);
    if (PAYLIST.part && !of(PAYLIST.part).length) PAYLIST.part = "";
    head.textContent = todo.length ? `${money(total(todo))} to pay` : "Nothing to pay now";
    road.replaceChildren(...Object.entries(PARTS).map(([part, [name, small]]) => { const mine = of(part); return el("li", {}, el("button", {type: "button", "aria-pressed": String(PAYLIST.part === part), disabled: !mine.length, onclick: () => { PAYLIST.part = PAYLIST.part === part ? "" : part; show(); }},
      el("strong", {}, name), el("b", {class: mine.length && ["late", "week", "held"].includes(part) ? "waits" : ""}, mine.length ? money(total(mine)) : "0"), el("small", {}, mine.length ? plural(mine.length, ["payment", "payments"]) : small))); }));
    const mine = (PAYLIST.part ? of(PAYLIST.part) : [...todo, ...of("held"), ...of("way")]).sort((a, b) => PAYLIST.part === "paid" ? (a.paid < b.paid ? 1 : -1) : PAYLIST.part ? (last(a) < last(b) ? -1 : 1) : 0);
    const ordered = PAYLIST.part ? mine : [["late", "week", "then"], ["held"], ["way"]].flatMap(g => mine.filter(r => g.includes(partOf(r))).sort((a, b) => last(a) < last(b) ? -1 : 1));
    const pill = (kind, text) => el("button", {type: "button", class: "quiet", "aria-pressed": String(PAYLIST.kind === kind), onclick: () => { PAYLIST.kind = kind; show(); }}, text);
    box.replaceChildren(el("div", {class: "cardhead"}, el("h2", {}, PAYLIST.part ? PARTS[PAYLIST.part][0] : "Open payments"), all.length ? el("div", {class: "filters", role: "group", "aria-label": "Paid for"}, PAYLIST.part ? el("button", {type: "button", class: "link", onclick: () => { PAYLIST.part = ""; show(); }}, "Show all open") : "", pill("", "All"), pill("goods", "Goods"), pill("freight", "Transport")) : ""),
      ordered.length ? el("ul", {class: "pays"}, ordered.map(r => payRow(r, txnOf.get(r.id)))) : el("p", {class: "muted"}, all.length ? "No open payment here. Paid ones are in the payment history." : "No payment yet. One is prepared when a bill is in the books."));
  };
  show();
  main.replaceChildren(el("div", {class: "head"}, el("div", {class: "today"}, el("p", {}, `Supplier Payments, ${date(TODAY)}. All go to a sandbox: a test, no real money.`), head), el("a", {class: "button quiet", href: "#/report/payments"}, "Payment History")), road,
    el("div", {class: "dashgrid"}, el("div", {}, box), el("div", {class: "beside"}, notYet(list, trips, all, holds), ruleCard(rule), paidLately(all, txnOf))));
  if (all.some(r => ["queued", "running", "new", "paying"].includes(r.state))) again(); else later();
}
