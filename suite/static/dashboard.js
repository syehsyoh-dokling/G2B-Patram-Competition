"use strict";
// The dashboard: what needs a person first, then where the work stands, then the days to pay, the gate and the money.
// It reads what the other pages read (home.js, freight.js, archive.js) and decides nothing.

const STAGES = ["Papers in", "Gate", "Check", "Books", "Pay goods", "Pay transport"];
const DASH = {at: null, kind: "", open: new Set()};  // what was chosen on the page; kept while it redraws
const KIND = {held: ["On hold", "M9 16h14"], you: ["Needs you", "M16 8.5v9M16 23h.01"], next: ["Ready", "M10 16h12M17 11l5 5-5 5"]};

function strip() {  // the line above the page: where Patram runs, and the measured results for root
  const line = document.getElementById("mode");
  if (sees("root")) line.append(el("a", {href: "#/results"}, "Accuracy Results"));
}

// ---------- what has to be done ----------
const plainly = text => ({"Flag: has an error": "The invoice has an error"})[text] || text.replace(/\.$/, "").replace(/^Hold: (.)/, (_, c) => c.toUpperCase());  // the sign beside it says "On hold" already
function tasksOf(jobs, items, wait, found, trips, pays, orders, holds) {  // -> [{at: stage, kind, text, name, sub, href}]
  const out = [], put = (at, kind, text, name, sub, href) => out.push({at, kind, text: plainly(text), name, sub, href});
  for (const x of items.filter(y => ["ready", "unclear"].includes(y.state))) {
    const p = wait.papers.find(y => y.id === x.id), name = x.name || x.sender || "Papers";
    if (p && ["waiting", "reading"].includes(p.state)) continue;  // nobody has to do anything: they wait for their truck
    put(0, p && p.state !== "here" || x.state === "unclear" ? "you" : "next", p ? PAPERS_WAIT[p.state][1] : x.state === "unclear" ? "Say what these papers are for" : "Start the check of papers that came in", name, x.subject || (p ? paperLine(p) : ""), "#/inbox");
  }
  for (const o of orders.filter(y => ["check", "failed"].includes(y.state))) put(0, "you", "Confirm the order that Patram read", o.came ? o.came.sender : "POs & Contracts", o.name.replace(/\.png$/, ""), "#/po/" + o.id);
  for (const t of wait.trucks.filter(y => ["late", "choose"].includes(y.state))) put(1, "you", TRUCK_WAITS[t.state][1], t.plate || "Number not read", `At the gate for ${lasting(t.minutes)}`, "#/camera");
  const stopped = new Set(found.map(f => f.txn));
  for (const f of found) { const t = jobs.find(y => y.txn_id === f.txn); put(t ? t.at.at + 1 : 2, "held", FOUND[f.state][1], f.txn, f.text, "#/tx/" + f.txn); }
  for (const t of jobs) if (t.at.group === "next" && holds.has(t.txn_id) && !stopped.has(t.txn_id)) { put(t.at.at + 1, "held", "Does not keep to its order", t.txn_id, holds.get(t.txn_id), "#/tx/" + t.txn_id); stopped.add(t.txn_id); }
  for (const t of jobs) if (["you", "next", "held"].includes(t.at.group) && !stopped.has(t.txn_id)) put(t.at.at + 1, t.at.group, t.at.todo, t.txn_id, t.title, "#/tx/" + t.txn_id);
  for (const j of trips.filter(y => y.truck === "GO")) {  // a trip whose truck is not GO waits at the gate already
    const [s, text] = owed(j, pays);
    if (["person", "stop", "failed"].includes(s)) put(5, s === "stop" ? "held" : text === OWED.READY[1] ? "next" : "you", text, j.txn, [j.read && j.read.transporter, j.result && j.result.amount && money(j.result.amount)].filter(Boolean).join(", "), "#/freight/" + j.id);
  }
  return out;
}

const sign = kind => drawing(`<svg viewBox="0 0 32 32" class="sign ${kind}" role="img" aria-label="${KIND[kind][0]}"><circle cx="16" cy="16" r="16"/><path d="${KIND[kind][1]}"/></svg>`);

function taskList(tasks) {
  const rows = new Map();
  for (const t of tasks) { const key = [t.at, t.kind, t.text].join("|"); rows.set(key, [...(rows.get(key) || []), t]); }  // the same reason five times is one row
  const order = Object.keys(KIND), sorted = [...rows].sort(([, [a]], [, [b]]) => order.indexOf(a.kind) - order.indexOf(b.kind) || b.at - a.at);
  const words = (t, more) => el("span", {class: "words"}, el("strong", {}, t.text), el("small", {}, `${KIND[t.kind][0]} at ${STAGES[t.at]}${more}`));
  return el("ul", {class: "tasks"}, sorted.map(([key, [t, ...rest]]) => el("li", {}, rest.length
    ? el("details", {open: DASH.open.has(key), ontoggle: ev => DASH.open[ev.currentTarget.open ? "add" : "delete"](key)}, el("summary", {}, sign(t.kind), words(t, ""), el("span", {class: "show"}, `Show ${rest.length + 1}`)),
      el("ul", {class: "each"}, [t, ...rest].map(x => el("li", {}, el("a", {href: x.href}, el("strong", {}, x.name), el("small", {}, x.sub || ""))))))
    : el("a", {href: t.href}, sign(t.kind), words(t, `, ${[t.name, t.sub].filter(Boolean).join(", ")}`), el("span", {class: "show"}, "Open")))));
}

function finder() {  // a word goes to the report, a question to the archive
  const q = el("input", {type: "search", maxlength: "200", placeholder: "Find a truck, invoice or vendor, or ask your documents", "aria-label": "Find a truck, invoice or vendor, or ask your documents"});
  return el("form", {class: "finder", role: "search", onsubmit: ev => {
    ev.preventDefault();
    const text = q.value.trim();
    if (!text) return;
    if (PLATE.test(text) || /[?\u0900-\u097F]/.test(text) || text.split(/\s+/).length > 5) { ARCHIVE.ask = text; location.hash = "#/library"; }
    else { Object.keys(ASKED).forEach(k => { ASKED[k] = ""; }); ASKED.q = text; location.hash = "#/report"; }
  }}, q, el("button", {class: "quiet"}, "Find"));
}

// ---------- the cards beside the list ----------
const cardHead = (title, href, text) => el("div", {class: "cardhead"}, el("h2", {}, title), el("a", {href}, text));

function gateCard(wait) {
  const paper = t => wait.papers.find(p => p.state === "here" && p.trucks[0] && p.trucks[0].id === t.id), alone = wait.papers.filter(p => p.state === "waiting").length;
  return el("section", {class: "card gatecard"}, cardHead("At the gate now", "#/camera", "Gate Camera"),
    wait.trucks.length ? el("ul", {class: "plain"}, wait.trucks.slice(0, 5).map(t => { const p = paper(t), [s, text] = TRUCK_WAITS[t.state]; return el("li", {class: "truckrow"}, t.plate ? el("b", {class: "plate"}, t.plate) : el("span", {}, "Number not read"), el("span", {class: "says " + s}, text, el("small", {}, `since ${t.at.slice(11, 16)}`)), p ? el("button", {onclick: meet(p.id, t.id)}, "Compare now") : ""); })) : el("p", {class: "muted"}, "No truck waits at the gate."),
    alone ? el("p", {class: "muted"}, el("a", {href: "#/inbox"}, `${plural(alone, ["set", "sets"])} of papers`), alone === 1 ? " waits for its truck." : " wait for their trucks.") : "",
    drawing('<svg class="boom" viewBox="0 0 360 68" preserveAspectRatio="xMidYMid slice" aria-hidden="true"><path d="M0 0h360v68H0z" fill="#0d3b2a"/><path d="M0 52h360v16H0z" fill="#08271c"/><path d="M22 18h16v42H22zM322 18h16v42h-16z" fill="#f7c600"/><path d="M38 30H322" stroke="#fff" stroke-width="10"/><path d="M54 30H322" stroke="#d93a20" stroke-width="10" stroke-dasharray="20 20"/></svg>'));
}

function purseCard(r) {  // cash and bank of the company, and of each part if there is more than one
  if (!r) return "";
  const [flow, now] = r.parts, k = flow.rows.length - 1, all = flow.rows[k].c[4], line = (name, x) => el("div", {}, el("dt", {}, name), el("dd", {}, x == null ? "–" : money(x)));
  return el("section", {class: "card"}, cardHead("Money of the company", "#/accounts/cash", "Details"),
    el("dl", {class: "purse"}, line("Owed to suppliers", now.rows[k].c[4]), line("Customers owe", now.rows[k].c[3]), line("Cash and bank", all), k > 1 ? flow.rows.slice(0, k).map(f => el("div", {class: "part"}, el("dt", {}, f.c[0]), el("dd", {}, f.c[4] == null ? "–" : money(f.c[4])))) : ""),
    all <= 0 && !flow.rows[k].c[1] ? el("p", {class: "muted"}, "No opening balance counts yet. ", el("a", {href: "#/accounts/enter"}, "Enter it")) : "");
}

// ---------- the page ----------
async function pageHome(turn) {
  const [list, items, pays, src, wait, m, trips, purse, orders] = await Promise.all([sync(), call("inbox/v1/items").catch(() => []), call("payments/v1/records").catch(() => []), call("inbox/v1/sources").catch(() => null), call("waiting").catch(() => NOROOM), call("library/v1/matches").catch(() => ({found: []})),
    call("freight/v1/trips?limit=0").catch(() => []), call("ledger/v1/reports/cash").catch(() => null), call("orders/v1/orders").then(x => x.orders).catch(() => [])]);
  if (turn !== showing) return;
  counted(items);
  const holds = await orderHolds();
  if (turn !== showing) return;
  const jobs = list.map(t => ({...t, at: where(t.links)})).filter(t => t.at), links = list.flatMap(t => t.links).filter(l => l.summary !== REMOVED);
  const tasks = tasksOf(jobs, items, wait, m.found.filter(openFinding), trips, pays, orders, holds), n = (kind, at) => tasks.filter(t => (!kind || t.kind === kind) && (at == null || t.at === at)).length;
  const [you, held, next] = ["you", "held", "next"].map(k => n(k)), due = pays.filter(openPay).filter(r => r.result.due).sort((a, b) => a.result.due < b.result.due ? -1 : 1);
  const says = [you && `${you} need${you === 1 ? "s" : ""} you`, held && `${held} ${held === 1 ? "is" : "are"} on hold`].filter(Boolean).join(", ") || (next ? `${next} ready for the next step` : "Nothing waits for you");
  const passed = (module, unit) => { const mine = links.filter(l => l.module === module); return mine.length ? `${mine.filter(l => l.status === "ok").length} of ${plural(mine.length, unit)} passed` : `No ${unit[0]} yet`; };
  const open = freight => { const mine = pays.filter(openPay).filter(r => (r.bill.kind === "freight") === freight); return mine.length ? `${money(mine.reduce((a, r) => a + Number(r.bill.grand_total), 0))} open` : "No payment open"; };
  const quiet = wait.papers.filter(p => ["waiting", "reading"].includes(p.state)).length;
  const under = [quiet ? `${quiet} wait${quiet === 1 ? "s" : ""} for a truck` : n("", 0) ? "From mail, folder or phone" : "No papers wait", passed("trucks", WORK.trucks.unit), passed("invoices", WORK.invoices.unit), passed("books", WORK.books.unit), open(false), open(true)];
  if (DASH.at != null && !n("", DASH.at)) DASH.at = null;
  const stage = (name, at) => { const k = n("", at); return el("li", {}, el("button", {type: "button", "aria-pressed": String(DASH.at === at), disabled: !k, onclick: () => { DASH.at = DASH.at === at ? null : at; DASH.kind = ""; show(); }}, el("strong", {}, name), el("b", {class: k ? "waits" : ""}, k ? `${k} wait${k === 1 ? "s" : ""}` : "0"), el("small", {}, under[at]))); };
  const road = el("ol", {class: "road", "aria-label": "Where the work stands"}), box = el("section", {class: "card do-next"});
  const show = () => {  // only what the choice changes
    road.replaceChildren(...STAGES.map(stage));
    if (DASH.kind && !n(DASH.kind, DASH.at)) DASH.kind = "";
    const mine = tasks.filter(t => (DASH.at == null || t.at === DASH.at) && (!DASH.kind || t.kind === DASH.kind));
    const filter = (kind, text) => n(kind, DASH.at) || !kind ? el("button", {type: "button", class: "quiet", "aria-pressed": String(DASH.kind === kind), onclick: () => { DASH.kind = kind; show(); }}, `${text} ${n(kind, DASH.at)}`) : "";
    box.replaceChildren(el("div", {class: "cardhead"}, el("h2", {}, "Do next", DASH.at == null ? "" : `: ${STAGES[DASH.at]}`), tasks.length ? el("div", {class: "filters", role: "group", "aria-label": "Show"}, DASH.at == null ? "" : el("button", {type: "button", class: "link", onclick: () => { DASH.at = null; DASH.kind = ""; show(); }}, "Show all steps"), filter("", "All"), filter("held", "On hold"), filter("you", "Need you"), filter("next", "Ready")) : ""),
      mine.length ? taskList(mine) : el("p", {class: "muted"}, jobs.length ? "Nothing waits for you." : "Start with a purchase order, with the mail, or with a new purchase."));
  };
  show();
  const proof = el("div", {});
  const work = ([k, w]) => el("a", {class: "work", href: "#/" + w.page}, w.picture(), el("h2", {}, w.title), el("p", {}, w.text));
  main.replaceChildren(el("div", {class: "topline"}, finder(), src && src.sources.length ? el("button", {class: "quiet", onclick: guarded(checkAll)}, "Check the mail now") : "", el("a", {class: "button", href: "#/new"}, "New purchase")),
    el("div", {class: "today"}, el("p", {}, date(TODAY)), el("h1", {}, says)), road,
    el("div", {class: "dashgrid"}, el("div", {}, box, jobs.length ? "" : [el("h2", {}, "What G2B does"), el("div", {class: "works"}, Object.entries(WORK).map(work))]),
      el("div", {class: "beside"}, el("section", {class: "card"}, cardHead("Last day to pay", "#/payments", "All payments"), due.length ? el("ul", {class: "plain"}, due.slice(0, 6).map(r => el("li", {}, payLink(r, list)))) : el("p", {class: "muted"}, "Nothing is due. A payment shows here once it is prepared.")),
        gateCard(wait), purseCard(purse), proof)));
  if (sees("root")) simulationsCard().then(c => proof.replaceWith(c), () => proof.remove());
  if (jobs.some(t => t.at.group === "running") || wait.papers.some(p => p.state === "reading") || orders.some(o => ["new", "queued", "running"].includes(o.state)) || items.some(x => ["collecting", "sorting", "starting"].includes(x.state))) again(); else later();
  for (const t of jobs) await onward(t.txn_id, t.at);
}
