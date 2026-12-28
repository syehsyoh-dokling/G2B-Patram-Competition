"use strict";
// The page of one purchase: at the left its five steps, in the middle the step that is open, at the right what to do now and what happened so far.
// The cards of the steps come from steps.js; this file only arranges them.

const TRIP = {txn: "", at: "", step: "", wish: null};  // the step a person opened; it is forgotten when the purchase moves on
const LEGS = [["trucks", "Gate", "the truck has come"], ["invoices", "Check", "the truck passed the gate"], ["books", "Books", "the invoice passed its check"], ["payments", "Pay goods", "the bill is in the books"], ["transport", "Pay transport", "the truck passed the gate"]];

async function transportOf(txn) {  // the second payment of a purchase: how it stands, and its card
  const j = (await call("freight/v1/trips?txn=" + txn).catch(() => []))[0];
  if (!j) return null;
  const pay = j.payment ? await call("payments/v1/records/" + j.payment).catch(() => null) : null, [s, text] = owed(j, pay ? [pay] : []), x = j.result || {}, v = j.read || {};
  const row = (name, value) => el("div", {}, el("dt", {}, name), el("dd", {}, value));
  const early = j.truck !== "GO" && !pay;  // while the gate has not passed the truck, the hold belongs to the gate
  return {s: early ? "none" : s, text: early ? "Waits for the gate" : text || WORD[s], card: el("section", {class: "card"}, el("div", {class: "cardhead"}, el("h2", {}, "Transport ", badge(s, text || WORD[s])), el("a", {href: "#/freight/" + j.id}, "Open")),
    j.read ? el("dl", {class: "purse"}, row("Transport company", v.transporter || "Not read"), row("Lorry receipt", v.receipt_number || "Not read"), row("Route", v.from_place || v.to_place ? route(v) : "Not read"), row("Weight", kg(v.weight_kg)), row("Agreed price", x.rate ? `${money(x.rate.price)} ${PER[x.rate.per]}` : "None yet"), row("Amount", money(x.amount))) : el("p", {}, "Patram is reading the lorry receipt."),
    x.why && x.why.length ? bullets(x.why) : "")};
}

function factsOf(row, invoice) {  // what the report knows; before the bill is in the books the invoice check knows more
  if (!row) return null;
  const seen = name => { const f = invoice && invoice.result && invoice.result.fields.find(x => x.field === name && FIELD[x.status] === "ok"); return f ? f.value : null; };
  return {...row, vendor: row.vendor || seen("supplier_name") || seen("seller_name"), gstin: row.gstin || seen("supplier_gstin") || seen("seller_gstin"), invoice: row.invoice || seen("invoice_number"), amount: row.amount ?? seen("grand_total")};
}

function tripHead(txn, title, row, state, text) {  // which purchase this is; it stays in sight while the page scrolls
  const fact = (name, value) => value ? el("div", {}, el("dt", {}, name), el("dd", {}, value)) : "";
  return el("header", {class: "triphead"}, el("div", {class: "tripname"}, el("a", {href: "#/report"}, "All purchases"), el("h1", {}, txn), el("span", {class: "muted"}, title)),
    row ? el("dl", {}, row.vehicle ? el("div", {}, el("dt", {}, "Truck"), el("dd", {}, el("b", {class: "plate"}, row.vehicle))) : "", fact("Vendor", row.vendor || row.gstin), fact("Invoice", row.invoice), fact("Amount", row.amount == null ? "" : money(row.amount))) : "",
    badge(TONE[state], text));
}

function rail(legs, open, pick) {
  return el("ol", {class: "rail", "aria-label": "Steps of this purchase"}, legs.map(g => el("li", {class: g.s}, el("button", {type: "button", "aria-current": g.key === open ? "step" : null, onclick: () => pick(g.key)}, el("i", {"aria-hidden": "true"}), el("span", {}, el("strong", {}, g.name), el("small", {}, g.text))))));
}

function askCard(txn, title, asked, of, examples) {
  const q = el("input", {type: "text", maxlength: "500", placeholder: examples[0] ? "For example: " + examples[0] : "A question in English or Hindi", "aria-label": "Question to the archive", list: "examples"});
  const now = el("div");
  return el("section", {class: "card"}, el("h2", {}, title), el("p", {class: "muted"}, "Asked to your ", el("a", {href: "#/archive"}, "archive"), ". The answer names its page; if no page holds it, it says so."),
    ...asked.map(l => of(l) && of(l).result ? answerCard(of(l)) : el("p", {}, "The library is not running.")), now,
    el("form", {class: "row", onsubmit: guarded(async () => {
      const text = q.value;
      if (!text.trim() || now.firstChild && now.firstChild.getAttribute("role") === "status") return;
      now.replaceChildren(asking(text));
      try { await askPatram(text, txn); q.value = ""; if (now.isConnected) draw(); } catch (e) { now.replaceChildren(refused(text, e)); }
    })}, q, el("datalist", {id: "examples"}, examples.map(x => el("option", {value: x}))), el("button", {class: "quiet"}, "Ask")));
}

async function pageTransaction(turn, txn) {
  const links = await call("transactions/v1/transactions/" + txn), records = await Promise.all(links.map(record));
  const [truck, examples, m, events, report, po, papers] = await Promise.all([transportOf(txn), call("library/v1/examples").catch(() => []), call("library/v1/matches?txn=" + txn).catch(() => ({found: []})), call(`transactions/v1/transactions/${txn}/events`).catch(() => []), call("report?q=" + txn).catch(() => null), call("po/" + txn).catch(() => ({})), poFields().catch(() => null)]);
  if (turn !== showing) return;
  const at = where(links), of = l => records[links.indexOf(l)], asked = links.filter(l => l.module === "library"), title = links[0].title || "";
  if (!at) {  // only questions, no purchase
    main.replaceChildren(el("p", {}, el("a", {href: "#/library"}, "All questions")), el("h1", {}, txn), askCard(txn, "Question", asked, of, examples));
    if (links.some(l => l.status === "running")) again();
    return;
  }
  const differs = m.found.filter(openFinding), row = factsOf(report && report.rows.find(r => r.txn === txn), of(links.filter(l => l.module === "invoices").at(-1))), now = at.link.module + at.link.record_id + at.link.status;
  const legs = LEGS.map(([key, name, after], k) => {
    const l = links.filter(x => x.module === key).at(-1);
    if (key === "transport" && truck) return {key, name, s: truck.s, text: truck.text};
    if (key === "invoices" && differs.length) return {key, name, s: FOUND[differs[0].state][0], text: FOUND[differs[0].state][1]};
    return l ? {key, name, s: l.status, text: l.summary || WORD[l.status]} : {key, name, s: "none", text: k < at.at ? "Not part of this purchase" : "Not started", after: k < at.at ? "" : after};
  });
  const first = differs.length && links.some(l => l.module === "invoices") ? "invoices" : at.group === "done" && truck && !["ok", "none"].includes(truck.s) ? "transport" : at.link.module;  // the step that matters now
  if (TRIP.txn !== txn || TRIP.at !== now + first) Object.assign(TRIP, {txn, at: now + first, step: first});
  if (TRIP.wish && TRIP.wish.txn === txn && (truck || TRIP.wish.step !== "transport")) TRIP.step = TRIP.wish.step;  // the page Payments sends a person to one payment
  TRIP.wish = null;
  const steps = el("div", {}), body = el("div", {class: "tripbody"}), others = m.found.filter(f => !openFinding(f));
  const card = l => { const c = stepCard(txn, links, l, of(l), l.module === "transport" ? l.status !== "ok" : l === at.link); if (links.filter(x => x.module === l.module).at(-1) === l && !toggled.has(l.module + l.record_id)) c.open = true; return c; };
  const show = () => {
    const g = legs.find(x => x.key === TRIP.step), mine = links.filter(l => l.module === g.key).reverse();  // the newest papers first
    steps.replaceChildren(rail(legs, g.key, key => { TRIP.step = key; show(); }));
    body.replaceChildren(...(g.key === "invoices" ? differs.map(matchCard) : []), g.key === "transport" && truck ? truck.card : "", ...mine.map(card),
      !mine.length && !(g.key === "transport" && truck) ? el("section", {class: "card"}, el("h2", {}, g.name), el("p", {}, g.after ? `Not started. It follows when ${g.after}.` : "This purchase began at a later step.")) : "", ...(g.key === "invoices" ? others.map(matchCard) : []));
  };
  show();
  const jump = () => {  // from the hint at the right to the place where a person decides
    TRIP.step = first; show();
    const place = body.querySelector("details[open] .doubt, form.confirm, .act") || body.firstElementChild;
    place.scrollIntoView({block: "center", behavior: matchMedia("(prefers-reduced-motion: reduce)").matches ? "auto" : "smooth"});
    const field = place.matches("input, button") ? place : place.querySelector("input:not([type=file]), button, select");
    if (field) field.focus({preventScroll: true});
  };
  const hint = nextStep(txn, at, differs.length > 0, first === "transport");
  const warn = differs.length && at.link.module !== "payments" && at.next !== "payments" ? el("section", {class: "now held"}, el("p", {}, `${FOUND[differs[0].state][1]}. The payment waits until you decide.`), el("button", {type: "button", onclick: jump}, "Compare the papers")) : "";
  if (warn) hint.querySelectorAll("button").forEach(b => b.classList.add("quiet"));  // comparing comes first
  else if (differs.length || ["you", "held"].includes(at.group) && links.some(l => l === at.link && l.status !== "failed")) hint.append(el("button", {type: "button", class: "quiet", onclick: jump}, differs.length ? "Compare the papers" : "Go to the decision"));
  else if (first === "transport") hint.append(el("button", {type: "button", class: "quiet", onclick: jump}, "Look at the transport"));
  const paid = links.some(l => l.module === "payments" && l.status === "ok"), order = papers ? poCard(papers, po) : "", held = po.stop && !paid;
  if (held) hint.querySelectorAll("button").forEach(b => { if (at.next === "payments") b.disabled = true; b.classList.add("quiet"); });
  if (at.group === "next" && !of(at.link)) hint.querySelectorAll("button").forEach(b => b.remove());  // another role does this step
  if (held && at.group === "next") { hint.className = "now you"; hint.querySelector("p").textContent = `${at.link.summary}. This is about the paper alone: the payment waits, see above.`; }
  const poWarn = held ? el("section", {class: "now held"}, el("p", {}, po.why[0] + (po.why.length > 1 ? ` And ${po.why.length - 1} more.` : "")), el("button", {type: "button", onclick: () => order.scrollIntoView({block: "start"})}, "Look at the order")) : "";
  const state = held && at.group === "next" ? "held" : at.group === "done" && first === "transport" ? "transport" : at.group === "next" && differs.length ? "you" : at.group;  // from the steps themselves: the report can be one step behind
  main.replaceChildren(tripHead(txn, title, row, state, state === "transport" ? "Goods paid, transport open" : GROUPS[state]), el("div", {class: "trip"}, el("div", {class: "tripsteps"}, steps), el("div", {class: "tripnow"}, el("h2", {}, "Do now"), warn, at.group === "held" ? [hint, poWarn] : [poWarn, hint]),
    el("div", {class: "tripmain"}, held ? order : "", body, held ? "" : order, askCard(txn, "Questions about this purchase", asked, of, examples)),
    el("aside", {class: "tripside"}, events.length ? el("section", {class: "card"}, el("h2", {}, "What happened"), el("ol", {class: "story"}, events.map(e => el("li", {}, el("time", {datetime: e.at}, `${date(e.at)}, ${e.at.slice(11, 16)}`), el("span", {}, e.text))))) : "",
      el("details", {class: "card"}, el("summary", {}, "Technical details"), el("ul", {class: "plain"}, links.map(l => el("li", {class: "muted"}, `Module ${l.module}, record ${l.record_id}`)))))));
  if (links.some(l => l.status === "running") || truck && truck.s === "running" || m.ready === false && links.some(l => l.module === "invoices") || m.found.some(f => !f.invoice.id)) again();
  else if (po.txn && !po.ready && (po.order || po.needed) || (po.papers || []).some(p => ["new", "queued", "running"].includes(p.state))) again();
  await onward(txn, at);
}
