"use strict";
// The report: every purchase in one row, from the day its papers came in to the day it was paid. Beside it the history of all payments and the history of GST.

const ASKED = {since: "", until: "", state: "", vendor: "", q: ""};
const TONE = {you: "person", next: "ok", running: "running", held: "stop", transport: "person", done: "ok"};

function reportTable(x) {
  const step = s => s ? el("td", {}, badge(s.status, WORD[s.status]), s.text ? el("small", {}, s.text) : "") : el("td", {class: "muted"}, "–");
  return el("div", {class: "scroll"}, el("table", {class: "log"}, el("thead", {}, el("tr", {}, ["Purchase", "Vendor", "Truck and invoice", "Amount", "Gate", "Invoice check", "Books", "Payment", "Transport", "State"].map(h => el("th", {scope: "col", class: h === "Amount" ? "n" : ""}, h)))),
    el("tbody", {}, x.rows.map(r => el("tr", {}, el("td", {}, tripLink(r.txn), el("small", {}, date(r.started) + " " + r.started.slice(11))), el("td", {}, r.vendor || "–", el("small", {}, r.gstin)), el("td", {}, r.vehicle ? el("b", {class: "plate"}, r.vehicle) : "–", el("small", {}, r.invoice)), el("td", {class: "n"}, money(r.amount)),
      step(r.trucks), step(r.invoices), step(r.books), r.paid ? el("td", {}, badge("ok", "Paid"), el("small", {}, date(r.paid) + (r.reference ? ", " + r.reference : ""))) : step(r.payments), el("td", {}, r.freight ? [badge(r.freight === "paid" ? "ok" : "person", r.freight === "paid" ? "Paid" : "Open"), el("small", {}, [r.freight_amount == null ? "amount not known yet" : money(r.freight_amount), r.carrier, r.freight_paid && date(r.freight_paid), r.freight_reference].filter(Boolean).join(", "))] : "–"),
      el("td", {}, badge(TONE[r.state], x.states[r.state]), r.notes ? el("small", {}, `${plural(r.notes, ["note", "notes"])} to look at`) : ""))))));
}

const PAID = {since: "", until: "", kind: "", party: "", state: "", q: ""};
const STANDS_TONE = {paid: "ok", way: "running", waits: "person", returned: "stop", refused: "stop"};

async function pagePaid(turn) {  // filter: truck service, one company of it, or the goods
  await sync();
  const q = "?" + new URLSearchParams(Object.entries(PAID).filter(([, v]) => v)), x = await call("report/payments" + q);
  if (turn !== showing) return;
  const set = (k, v) => { PAID[k] = v; if (k === "kind") PAID.party = ""; draw(); }, day = (k, t) => { const i = el("input", {type: "date", value: PAID[k], onchange: () => { i.defaultValue = i.value; set(k, i.value); }}); return el("label", {}, t, i); };
  const choose = (k, t, all, list) => el("label", {}, t, el("select", {onchange: ev => set(k, ev.target.value)}, el("option", {value: ""}, all), list.map(([v, n]) => el("option", {value: v, selected: v === PAID[k]}, n))));
  const find = el("input", {type: "search", value: PAID.q, maxlength: 100, placeholder: "ID, invoice, lorry receipt, bank reference", "aria-label": "Search in the payments"}), t = x.totals, sum = k => `${x.kinds[k]}: ${plural(t.paid[k].count, ["payment", "payments"])}, ${money(t.paid[k].amount)}`;
  const kinds = PAID.kind ? [PAID.kind] : Object.keys(x.kinds), who = PAID.kind === "freight" ? ["Truck company", "All truck companies"] : PAID.kind === "goods" ? ["Supplier", "All suppliers"] : ["Paid to", "All companies"];
  main.replaceChildren(el("div", {class: "head"}, el("div", {}, el("h1", {}, "Payment History"), el("p", {class: "muted"}, "Every payment that was prepared in Pay: for the goods, and for the truck service that brought them.")),
      el("div", {class: "row noprint"}, el("a", {class: "button quiet", href: "/api/report/payments.csv" + q, download: true}, "Table for Excel"), el("button", {class: "quiet", onclick: () => window.print()}, "Print"))),
    el("form", {class: "row noprint filter", onsubmit: ev => { ev.preventDefault(); find.defaultValue = find.value; set("q", find.value.trim()); }}, choose("kind", "Paid for", "Goods and truck service", Object.entries(x.kinds)), choose("party", who[0], who[1], x.parties.map(p => [p, p])), choose("state", "State", "All states", Object.entries(x.states)),
      day("since", "From"), day("until", "to"), el("label", {}, "Find", find), el("button", {class: "quiet"}, "Find"), Object.values(PAID).some(Boolean) ? el("button", {type: "button", class: "quiet", onclick: () => { Object.keys(PAID).forEach(k => PAID[k] = ""); draw(); }}, "Show all") : ""),
    el("p", {}, `${t.count} of ${plural(x.all, ["payment", "payments"])}. Paid: ${kinds.map(sum).join(". ")}.`, kinds.length > 1 ? ` Together ${money(kinds.reduce((s, k) => s + t.paid[k].amount, 0))}.` : ""),
    x.rows.length ? bankPages(x) : el("p", {class: "card"}, x.all ? "No payment fits this choice." : "No payment yet."),
    t.parties.length > 1 ? el("section", {class: "card"}, el("h2", {}, "Paid to each company"), el("table", {class: "log"}, el("thead", {}, el("tr", {}, ["Company", "Paid for", "Payments", "Paid"].map((h, k) => el("th", {scope: "col", class: k > 1 ? "n" : ""}, h)))), el("tbody", {}, t.parties.map(p => el("tr", {}, el("td", {}, p.party || "–"), el("td", {}, x.kinds[p.kind]), el("td", {class: "n"}, String(p.count)), el("td", {class: "n"}, money(p.amount))))))) : "");
  later();
}

async function pageTax(turn) {  // the numbers come from the journal; the forms for the tax office stay under Accounts
  const s = await call("ledger/v1/state");
  if (!s.periods.includes(PERIOD)) PERIOD = s.periods[0];
  const q = `?period=${PERIOD}`, r = await call("ledger/v1/reports/gsthistory" + q);
  if (turn !== showing) return;
  const period = el("select", {"aria-label": "Month or year", onchange: () => { PERIOD = period.value; draw(); }}, s.periods.map(p => el("option", {value: p, selected: p === PERIOD}, monthName(p)))), down = (kind, text) => el("a", {class: "button quiet", href: `/api/ledger/v1/reports/gsthistory/${kind}${q}`, download: ""}, text);
  main.replaceChildren(el("div", {class: "head"}, el("div", {}, el("h1", {}, "GST History"), el("p", {class: "muted"}, "GST month by month, and every bill and sale behind it. The forms GSTR-1, GSTR-3B and GSTR-9 are under ", el("a", {href: "#/accounts/gstr3b"}, "Tax Returns"), ".")),
    el("div", {class: "row noprint"}, period, down("csv", "CSV"), down("xlsx", "Excel"), el("button", {class: "quiet", onclick: () => window.print()}, "Print or PDF"))), gstChart(r), sheet(r, s));
  later();
}

async function pageReport(turn) {
  await sync();  // the newest state of every step, before it is counted
  const q = "?" + new URLSearchParams(Object.entries(ASKED).filter(([, v]) => v)), x = await call("report" + q);
  if (turn !== showing) return;
  const set = (k, v) => { ASKED[k] = v; draw(); }, day = (k, t) => { const i = el("input", {type: "date", value: ASKED[k], onchange: () => { i.defaultValue = i.value; set(k, i.value); }}); return el("label", {}, t, i); };
  const choose = (k, t, all, list) => el("label", {}, t, el("select", {onchange: ev => set(k, ev.target.value)}, el("option", {value: ""}, all), list.map(([v, n]) => el("option", {value: v, selected: v === ASKED[k]}, n))));
  const find = el("input", {type: "search", value: ASKED.q, maxlength: 100, placeholder: "Truck, invoice, ID, bank reference", "aria-label": "Search in the report"}), t = x.totals;
  main.replaceChildren(el("div", {class: "head"}, el("div", {}, el("h1", {}, "Purchase Report"), el("p", {class: "muted"}, "Every purchase, from its papers to its payment. Each column comes from the module that did the step.")),
      el("div", {class: "row noprint"}, el("a", {class: "button quiet", href: "/api/report.csv" + q, download: true}, "Table for Excel"), el("button", {class: "quiet", onclick: () => window.print()}, "Print"))),
    el("form", {class: "row noprint filter", onsubmit: ev => { ev.preventDefault(); find.defaultValue = find.value; set("q", find.value.trim()); }}, day("since", "Papers from"), day("until", "to"), choose("state", "State", "All states", Object.entries(x.states)), choose("vendor", "Vendor", "All vendors", x.vendors), el("label", {}, "Find", find), el("button", {class: "quiet"}, "Find"),
      Object.values(ASKED).some(Boolean) ? el("button", {type: "button", class: "quiet", onclick: () => { Object.keys(ASKED).forEach(k => ASKED[k] = ""); draw(); }}, "Show all") : ""),
    el("p", {}, `${t.count} of ${plural(x.all, ["purchase", "purchases"])}. Together paid ${money(t.paid + t.transport_paid)}.`), moneyFlow(t, x.checks),
    x.rows.length ? reportTable(x) : el("p", {class: "card"}, x.all ? "No purchase fits this choice." : "No purchase yet."));
  if (t.states.running) again(); else later();
}
