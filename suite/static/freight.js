"use strict";
// The page "Transport": every trip with what its transport costs, the agreed prices, and the payments to the transport companies.
// The goods are paid to the supplier on the page Payments; both payments of a purchase carry the same ID.

const OWED = {READY: ["person", "Ready to pay"], HOLD: ["stop", "Hold: do not pay"], PERSON: ["person", "Needs a person"], WAIT: ["none", "Not arrived yet"]};
const PER = {trip: "for a trip", tonne: "for a tonne"};
const kg = x => x == null ? "–" : Number(x).toLocaleString("en-IN", {maximumFractionDigits: 3}) + " kg";
const route = v => v.from_place || v.to_place ? `${v.from_place || "any place"} to ${v.to_place || "any place"}` : "Any route";
const lasts = r => `${date(r.valid_from)} to ${r.valid_until ? date(r.valid_until) : "further notice"}`;
const typed = (label, attrs) => { const i = el("input", {type: "text", autocomplete: "off", ...attrs}); return [el("label", {}, label, i), i]; };
const grid = (heads, rows) => el("div", {class: "scroll"}, el("table", {}, el("thead", {}, el("tr", {}, heads.map(h => el("th", {class: h[0] === "#" ? "n" : ""}, h.replace("#", ""))))), el("tbody", {}, rows)));

function owed(j, pays) {  // how the transport of one trip stands
  const p = j.payment && pays.find(x => x.id === j.payment);
  if (p && p.state !== "rejected") return judge("payments", p);
  if (j.state === "failed") return ["failed", "Patram did not answer"];
  if (j.state !== "ready") return ["running", ""];
  return j.result.outcome === "PERSON" && !j.result.rate && j.truck === "GO" ? ["person", "Agreed price missing"] : OWED[j.result.outcome];
}

async function pageFreight(turn, id) {
  if (/^\d+$/.test(id || "")) return pageTransport(turn, id);
  const [trips, prices, all] = await Promise.all([call("freight/v1/trips?limit=0"), call("freight/v1/rates"), call("payments/v1/records?limit=0").catch(() => [])]);
  if (turn !== showing) return;
  const pays = all.filter(p => p.bill.kind === "freight"), sum = list => list.reduce((a, x) => a + Number(x), 0);
  const open = trips.filter(j => j.state === "ready" && j.result.outcome === "READY" && !(j.payment && j.pay_state !== "rejected")), paid = pays.filter(p => p.state === "paid");
  main.replaceChildren(el("h1", {}, "Freight & Rates"), el("p", {class: "lead"}, "What each truck costs, worked out from the agreed price, and what was paid. The goods are paid to the supplier on the page ", el("a", {href: "#/payments"}, "Supplier Payments"), "."),
    el("div", {class: "haul"}, el("div", {}, trips.length ? [el("p", {}, `${plural(trips.length, ["trip", "trips"])}; ${open.length ? `${money(sum(open.map(j => j.result.amount)))} ready to pay` : "nothing ready to pay"}.`), el("ul", {class: "roads"}, trips.map(j => tripRoad(j, pays)))] : el("p", {class: "card"}, "No truck has arrived yet. A trip appears here after its papers were checked at the gate."),
    el("section", {class: "card"}, el("h2", {}, "Payment history"), pays.length ? [el("p", {class: "muted"}, `${money(sum(paid.map(p => p.bill.grand_total)))} paid for ${plural(paid.length, ["trip", "trips"])}, in a sandbox: no real money.`),
      grid(["Trip", "Transport company", "Lorry receipt", "#Amount", "Paid", "Reference of the bank", "State"], pays.map(p => { const [s, text] = judge("payments", p); return el("tr", {}, el("td", {}, el("a", {href: "#/tx/" + p.bill.txn}, p.bill.txn)), el("td", {}, p.bill.supplier_name), el("td", {}, p.bill.invoice_number),
        el("td", {class: "n"}, money(p.bill.grand_total)), el("td", {}, p.paid ? date(p.paid) : "–"), el("td", {}, p.reference || "–"), el("td", {}, badge(s, text || WORD[s]))); }))] : el("p", {class: "muted"}, "No transport was paid yet."))), el("aside", {}, pricesCard(prices))));
  if (trips.some(j => ["new", "queued", "running"].includes(j.state)) || pays.some(p => ["new", "queued", "running", "paying"].includes(p.state)) || prices.readings.some(r => ["new", "queued", "running"].includes(r.state))) again(); else later();
}

// ---------- the agreed prices ----------
function priceForm(v, button, extra, saved) {
  const [a, who] = typed("Transport company", {value: v.transporter || "", maxlength: "120"}), [b, from] = typed("From (empty: any place)", {value: v.from_place || "", maxlength: "80"}), [c, to] = typed("To (empty: any place)", {value: v.to_place || "", maxlength: "80"});
  const per = el("select", {}, Object.entries({trip: "One trip", tonne: "One tonne (1,000 kg)"}).map(([k, t]) => el("option", {value: k, selected: k === v.per}, t)));
  const [d, price] = typed("Price (₹)", {type: "number", min: "0.01", step: "0.01", value: v.price || ""}), [e, since] = typed("From day", {type: "date", value: v.valid_from || ""}), [f, until] = typed("Until day (empty: no end)", {type: "date", value: v.valid_until || ""});
  return el("form", {class: "grid", onsubmit: guarded(async () => {
    if (!since.value) { since.focus(); throw new Error("Give the first day of this price"); }
    await call("freight/v1/rates", {transporter: who.value, from_place: from.value, to_place: to.value, per: per.value, price: price.value, valid_from: since.value, valid_until: until.value || null, ...extra});
    toast("The price is saved"); await (saved && saved()); draw();
  })}, a, b, c, el("label", {}, "Price is for", per), d, e, f, el("button", {}, button));
}

function pricesCard({rates, readings}) {
  const now = rates.filter(r => !r.ended), old = rates.filter(r => r.ended);
  const end = r => guarded(async () => { const why = el("input", {type: "text", maxlength: "200", "aria-label": "Reason", placeholder: "Reason"}), cell = document.getElementById("end" + r.id); cell.replaceChildren(el("form", {class: "row", onsubmit: guarded(async () => { await call(`freight/v1/rates/${r.id}/end`, {why: why.value}); draw(); })}, why, el("button", {class: "quiet"}, "End it"))); why.focus(); });
  const row = r => el("tr", {}, el("td", {}, r.transporter), el("td", {}, route(r)), el("td", {class: "n"}, money(r.price)), el("td", {}, PER[r.per]), el("td", {}, lasts(r)), el("td", {}, r.document ? el("a", {href: `/api/library/v1/documents/${r.document}/file`, target: "_blank"}, r.source) : r.source),
    el("td", {id: "end" + r.id}, r.ended ? `Ended ${date(r.ended)}: ${r.why}` : el("button", {class: "quiet", onclick: end(r)}, "End")));
  const heads = ["Transport company", "Route", "#Price", "Per", "Valid", "Source", ""];
  return el("section", {class: "card"}, el("h2", {}, "Agreed prices"), el("p", {class: "muted"}, "A price counts for trucks that arrive on its days. It is never changed: end it and add the new one."),
    now.length ? grid(heads, now.map(row)) : el("p", {}, "No price yet. Add one, or let Patram read it from a contract."), old.length ? el("details", {}, el("summary", {}, `Ended prices (${old.length})`), grid(heads, old.map(row))) : "",
    ...readings.filter(r => r.state !== "closed").map(r => readingCard(r, now)),
    el("details", {}, el("summary", {}, "Add a price by hand"), priceForm({}, "Save this price", {})), fromPaper());
}

function fromPaper() {  // a contract from the archive, or a file from this computer
  const found = el("div", {}), q = el("input", {type: "text", value: "transport contract rate per tonne", "aria-label": "Words to look for in the archive"});
  const give = async (blob, name, document) => { const f = new FormData(); f.append("files", blob, name); f.append("name", name); if (document) f.append("document", document); await call("freight/v1/readings", f); draw(); };
  const file = el("input", {type: "file", accept: "image/*,application/pdf", "aria-label": "Contract or rate card", onchange: guarded(async () => { if (file.files.length) await give(file.files[0], file.files[0].name); })});
  const look = guarded(async () => {
    const hits = (await call("library/v1/find?q=" + encodeURIComponent(q.value))).hits;
    found.replaceChildren(hits.length ? el("ul", {class: "plain"}, hits.slice(0, 8).map(h => el("li", {class: "source"}, el("a", {href: `/api/library/v1/documents/${h.id}/file`, target: "_blank"}, el("strong", {}, h.name), el("small", {}, h.folder)),
      el("button", {class: "quiet", onclick: guarded(async () => { const r = await fetch(`/api/library/v1/documents/${h.id}/file`); if (!r.ok) throw new Error("The document is missing"); await give(await r.blob(), h.name, h.id); })}, "Read its prices")))) : el("p", {class: "muted"}, "Nothing found in the archive."));
  });
  return el("details", {}, el("summary", {}, "Read prices from a contract"), el("p", {class: "muted"}, "Patram reads the paper twice. Nothing counts before you save it."),
    el("form", {class: "row", onsubmit: look}, q, el("button", {class: "quiet"}, "Search the archive"), el("label", {class: "button quiet"}, "Choose a file", file)), found);
}

function readingCard(r, saved) {
  const close = async () => { await call(`freight/v1/readings/${r.id}/close`, {}); }, done = el("button", {class: "quiet", onclick: guarded(async () => { await close(); draw(); })}, "Close");
  const box = (...kids) => el("div", {class: "reading"}, el("h3", {}, "Prices in ", r.name), ...kids);
  if (["new", "queued", "running"].includes(r.state)) return box(el("p", {class: "muted"}, "Patram is reading this paper."));
  if (r.state !== "ready") return box(el("p", {}, r.state === "failed" ? "Patram did not answer." : "The demo has saved answers for the sample contract only."), done);
  const x = r.result, pages = Array.from({length: r.pages}, (_, k) => el("a", {href: `/api/freight/v1/readings/${r.id}/pages/${k + 1}`, target: "_blank"}, `Page ${k + 1}`, " "));
  return box(el("p", {}, `${plural(x.rows.length, ["price", "prices"])} found. Compare with the paper, then save the ones you want: `, pages),
    x.rows.map(p => saved.some(s => s.source === r.name && s.per === p.per && s.from_place === p.from_place && s.to_place === p.to_place && Number(s.price) === Number(p.price)) ? el("p", {}, badge("ok", "Saved"), ` ${route(p)}, ${money(p.price)} ${PER[p.per]}`) : [el("p", {}, badge(p.sure ? "ok" : "person", p.sure ? "Read twice, the same" : "The two readings differ: check it"), ` Page ${p.page}`), priceForm({...x, ...p}, "Save this price", {source: r.name.slice(0, 200), document: r.document})]), done);
}

// ---------- the transport of one trip ----------
async function pageTransport(turn, id) {
  const j = await call("freight/v1/trips/" + id), pays = j.payment ? [await call("payments/v1/records/" + j.payment).catch(() => null)].filter(Boolean) : [];
  if (turn !== showing) return;
  const [s, text] = owed(j, pays);
  main.replaceChildren(el("p", {}, el("a", {href: "#/freight"}, "Freight & Rates")), el("h1", {}, "Transport of ", el("a", {href: "#/tx/" + j.txn}, j.txn), " ", badge(s, text || WORD[s])), el("section", {class: "card"}, transportBody(j, pays[0])));
  if (["new", "queued", "running"].includes(j.state)) again();
}

function transportBody(j, pay) {
  const act = (what, body) => guarded(async () => { await call(`freight/v1/trips/${j.id}/${what}`, body()); draw(); }), v = j.read, x = j.result, open = !(pay && pay.state !== "rejected") && !(j.payment && !pay);
  const sheet = kids => el("div", {class: "sheet"}, el("div", {class: "pages"}, el("a", {href: `/api/freight/v1/trips/${j.id}/pages/1?${j.truck_record}`, target: "_blank"}, el("img", {src: `/api/freight/v1/trips/${j.id}/pages/1?${j.truck_record}`, alt: "Lorry receipt, open in full size"}))), el("div", {}, kids));
  if (j.state !== "ready" && j.state !== "failed" || !v) return sheet(el("p", {class: "muted"}, j.state === "failed" ? "Patram did not answer. The next change of this trip tries again." : "Patram is reading the lorry receipt."));
  const out = [];
  if (x) out.push(parts([el("p", {}, `${v.transporter || "Transport company not read"}, lorry receipt ${v.receipt_number || "not read"}, ${route(v)}, ${kg(v.weight_kg)}.`), v.freight ? el("p", {class: "muted"}, `Freight on the receipt: ${v.freight}.`) : "",
      j.edits && j.edits.length ? el("p", {class: "muted"}, `Changed by a person: ${j.edits.flatMap(e => e.changed.map(c => c[0].replaceAll("_", " "))).join(", ") || "compared, nothing changed"}.`) : ""],
    [x.rate ? el("p", {}, `Agreed: ${money(x.rate.price)} ${PER[x.rate.per]}, ${route(x.rate)}, ${lasts(x.rate)}. Source: ${x.rate.source}.`) : "", x.how ? el("p", {}, x.how) : "", j.billed ? el("p", {}, `Bill of the transport company${j.billed.number ? " " + j.billed.number : ""}: ${money(j.billed.amount)}.`) : "", x.why.length ? bullets(x.why) : ""],
    [el("p", {class: "answer"}, x.note.text), by(x.note.by)]));
  if (pay) out.push(el("p", {}, `Payment: ${money(pay.bill.grand_total)}, ${(judge("payments", pay)[1] || "being prepared").toLowerCase()}. `, el("a", {href: "#/tx/" + j.txn}, "Open it in the purchase")));
  if (!open || !x || x.outcome === "WAIT") return sheet(out);
  const todo = el("div", {class: "act"});
  if (x.outcome === "READY") todo.append(el("div", {class: "row"}, el("button", {onclick: guarded(async () => { location.hash = "#/tx/" + (await call("freight-pay/" + j.id, {})).txn_id; })}, `Prepare the payment of ${money(x.amount)}`)), el("p", {class: "muted"}, "You approve it on the page of the purchase."));
  if (!x.rate && j.rates.length) {
    const pick = el("select", {"aria-label": "Agreed price"}, j.rates.map(r => el("option", {value: r.id}, `${route(r)}: ${money(r.price)} ${PER[r.per]}`))), why = el("input", {type: "text", maxlength: "200", placeholder: "Reason, for example: Surat is in Gujarat", "aria-label": "Reason"});
    todo.append(el("form", {class: "row", onsubmit: act("choose", () => ({rate: Number(pick.value), why: why.value}))}, pick, why, el("button", {class: "quiet"}, "Use this price")));
  } else if (!x.rate) todo.append(el("p", {}, el("a", {class: "button", href: "#/freight"}, "Add the agreed price")));
  const [bn, no] = typed("Number of their bill", {maxlength: "40", value: j.billed ? j.billed.number : ""}), [ba, sum] = typed("Amount they ask for (₹)", {type: "number", min: "0.01", step: "0.01", value: j.billed ? j.billed.amount : ""});
  todo.append(el("details", {open: !!j.billed}, el("summary", {}, "Compare with the bill of the transport company"), el("form", {class: "grid", onsubmit: act("bill", () => ({number: no.value, amount: sum.value || null}))}, bn, ba, el("button", {class: "quiet"}, "Compare"))));
  const f = {transporter: "Transport company", receipt_number: "Lorry receipt number", from_place: "From", to_place: "To", weight_kg: "Weight in kg"}, free = new Set([...v.doubt.map(d => d === "weight" ? "weight_kg" : d), ...(j.edits || []).flatMap(e => e.changed.map(c => c[0])), ...Object.keys(f).filter(k => v[k] == null)]),
    fields = Object.entries(f).map(([k, label]) => [k, ...typed(label, {value: v[k] || "", readonly: !free.has(k), title: free.has(k) ? "" : "Read for certain; it stays as it is printed"})]);
  if (free.size)
  todo.append(el("details", {open: v.doubt.length > 0}, el("summary", {}, "Complete what was in doubt"), el("form", {class: "grid", onsubmit: act("values", () => { const b = Object.fromEntries(fields.map(([k, , i]) => [k, i.value.trim()])); return {...b, weight_kg: b.weight_kg || null}; })}, fields.map(([, label]) => label), el("button", {class: "quiet"}, "Save these values"))));
  return sheet([...out, todo]);
}

