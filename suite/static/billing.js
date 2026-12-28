"use strict";
// The page "Customer Billing": what the truck company and the distributor charge, from their own price lists, and the money that came in.
// The program on the server works out every amount; this page only shows it.

let SELLER = "", DRAFT = {};
const SELLS = {transport: {name: "Truck company", per: {trip: "One trip", tonne: "One tonne (1,000 kg)"}, sheet: "price_table_transport.csv"}, goods: {name: "Distributor and warehouse", per: {tonne: "One tonne (1,000 kg)", piece: "One piece"}, sheet: "price_table_goods.csv"}};
const PRICED = {trip: "for a trip", tonne: "for a tonne", piece: "for a piece"};
const PAIDIN = {open: ["none", "Open"], part: ["person", "Partly paid"], late: ["stop", "Late"], paid: ["ok", "Paid"], cancelled: ["none", "Cancelled"]};
const LANDS = {"01": "Jammu and Kashmir", "02": "Himachal Pradesh", "03": "Punjab", "04": "Chandigarh", "05": "Uttarakhand", "06": "Haryana", "07": "Delhi", "08": "Rajasthan", "09": "Uttar Pradesh", "10": "Bihar", "11": "Sikkim", "12": "Arunachal Pradesh", "13": "Nagaland", "14": "Manipur", "15": "Mizoram", "16": "Tripura", "17": "Meghalaya", "18": "Assam", "19": "West Bengal",
  "20": "Jharkhand", "21": "Odisha", "22": "Chhattisgarh", "23": "Madhya Pradesh", "24": "Gujarat", "26": "Dadra and Nagar Haveli and Daman and Diu", "27": "Maharashtra", "29": "Karnataka", "30": "Goa", "31": "Lakshadweep", "32": "Kerala", "33": "Tamil Nadu", "34": "Puducherry", "35": "Andaman and Nicobar Islands", "36": "Telangana", "37": "Andhra Pradesh", "38": "Ladakh"};
const choose = (label, options, value) => { const s = el("select", {}, options.map(([v, t]) => el("option", {value: v, selected: v === value}, t))); return [el("label", {}, label, s), s]; };
const askWhy = (text, go) => { const i = el("input", {type: "text", required: true, minlength: 3, maxlength: 200, placeholder: "Reason", "aria-label": "Reason"}); return el("form", {class: "row", onsubmit: guarded(async () => { await go(i.value); i.value = i.defaultValue; draw(); })}, i, el("button", {class: "quiet"}, text)); };

async function pageBilling(turn, id) {
  if (/^\d+$/.test(id || "")) return pageOneBill(turn, id);
  const s = await call("billing/v1/state");
  if (turn !== showing) return;
  if (!s.units.length) { main.replaceChildren(el("h1", {}, "Customer Billing"), el("p", {}, "Your account belongs to no part of the company that sells.")); return; }
  if (!s.units.includes(SELLER)) { SELLER = s.units[0]; DRAFT = {}; }
  const bills = s.bills.filter(b => b.unit === SELLER), live = bills.filter(b => b.state !== "cancelled"), sum = (list, k) => list.reduce((a, b) => a + Number(b[k]), 0), late = live.filter(b => b.state === "late");
  const got = bills.flatMap(b => b.money.map(m => ({...m, b}))).sort((a, b) => a.date < b.date ? 1 : -1);
  main.replaceChildren(el("h1", {}, "Customer Billing"), el("p", {class: "lead"}, SELLER === "transport" ? "What your customers owe for each trip, from your own prices, and what they paid." : "What your customers owe for the goods, by weight or by piece, and what they paid."),
    s.units.length > 1 ? el("div", {class: "tabs"}, s.units.map(u => el("a", {href: "#/billing", "aria-current": u === SELLER ? "page" : null, onclick: ev => { ev.preventDefault(); SELLER = u; DRAFT = {}; draw(); }}, SELLS[u].name))) : "",
    live.length ? owedBar(live, late, sum) : "",
    el("div", {class: "billbook"}, billForm(s), bills.length ? el("ul", {class: "foils", "aria-label": "Bills"}, bills.map(counterfoil)) : el("div", {class: "foils"}, el("p", {}, "No bill yet. Each bill you issue leaves its stub here."))),
    sellPrices(s),
    el("section", {class: "card"}, el("h2", {}, "Money that came in"), got.length ? grid(["Day", "Customer", "Bill", "#Amount", "How", "Reference", ""], got.map(m => el("tr", {}, el("td", {}, date(m.date)), el("td", {}, m.b.customer), el("td", {}, el("a", {href: "#/billing/" + m.b.id}, m.b.number)), el("td", {class: "n"}, money(m.amount)), el("td", {}, m.way === "cash" ? "Cash" : "Bank"), el("td", {}, m.reference || "–"), el("td", {}, m.gone ? `Withdrawn: ${m.why}` : "")))) : el("p", {class: "muted"}, "Nothing yet. A person writes it down on the page of the bill.")));
}

// ---------- a new bill ----------
function billForm(s) {
  const d = DRAFT, truck = SELLER === "transport", names = [...new Set(s.bills.map(b => b.customer))], items = [...new Set(s.prices.filter(p => !p.ended && p.item).map(p => p.item))];
  const f = {}, add = (k, label, attrs) => { const [l, i] = typed(label, {value: d[k] || "", ...attrs}); f[k] = i; return l; }, list = (id, all) => el("datalist", {id}, all.map(x => el("option", {value: x})));
  const [placeLabel, place] = choose("State of the customer", [["", "From the GSTIN"], ...Object.entries(LANDS)], d.place || ""), out = el("div", {role: "status"});
  const body = () => ({unit: SELLER, ...Object.fromEntries(Object.entries(f).map(([k, i]) => [k, i.value.trim()])), place: place.value, days: Number(f.days.value || 0), weight_kg: f.weight_kg.value || null, pieces: f.pieces ? f.pieces.value || null : null, paper: d.paper || null});
  const take = async (blob, name, page) => {
    const form = new FormData(); form.append("file", blob, name); form.append("unit", SELLER); form.append("page", page || 1);
    out.textContent = "Patram is reading the lorry receipt";
    try {
      const r = await call("billing/v1/papers", form), v = r.read || {};
      DRAFT = {...body(), paper: r.paper, receipt: v.receipt_number, weight_kg: v.weight_kg, ...(truck ? {from_place: v.from_place, to_place: v.to_place} : {})};
      toast(!r.read ? "The demo has saved answers for the sample receipts only: type the values" : v.doubt.length ? "Read. Two looks differed on some values: fill the empty fields" : "Read twice, the same. Now choose the customer");
      draw();
    } catch (e) { out.textContent = ""; throw e; }
  };
  const file = el("input", {type: "file", accept: "image/*,application/pdf", "aria-label": "Lorry receipt", onchange: guarded(async () => { if (file.files.length) await take(file.files[0], file.files[0].name); })});
  const sample = samples.find(x => x.module === "trucks");
  const form = el("form", {class: "grid", onsubmit: guarded(async () => {
    const x = body(), q = await call("billing/v1/quote", x);
    DRAFT = x;
    out.replaceChildren(el("p", {class: "answer"}, `${q.what}: ${q.how} make ${money(q.taxable)}` + (Number(q.rate) ? `, with ${q.rate}% GST ${money(q.total)}.` : ". No GST.")),
      el("button", {type: "button", onclick: guarded(async () => { const b = await call("billing/v1/bills", {...x, total: q.total}); DRAFT = {}; form.reset(); location.hash = "#/billing/" + b.id; })}, `Issue the bill of ${money(q.total)}`));
  })}, add("customer", "Customer", {required: true, minlength: 2, maxlength: 120, list: "buyers"}), add("gstin", "GSTIN, if there is one", {maxlength: 15}), placeLabel, add("date", truck ? "Day of the trip" : "Day of the bill", {type: "date", required: true, max: s.today, value: d.date || s.today}), add("days", "Pay within so many days", {type: "number", min: 0, max: 365, value: d.days ?? 30}),
    truck ? [add("from_place", "From", {maxlength: 80}), add("to_place", "To", {maxlength: 80})] : add("item", "Goods", {required: true, maxlength: 120, list: "wares"}),
    add("receipt", "Lorry receipt number", {maxlength: 40}), add("weight_kg", "Weight in kg", {type: "number", min: "0.001", step: "0.001"}), truck ? "" : add("pieces", "Pieces, if priced by piece", {type: "number", min: "0.001", step: "0.001"}), el("button", {}, "Work out the amount"));
  return el("section", {class: "card"}, el("h2", {}, "New bill"), el("p", {class: "muted"}, "Let Patram read the lorry receipt, or type the values. The price comes from your list below."),
    el("div", {class: "row"}, el("label", {class: "button quiet"}, "Read a lorry receipt", file), sample ? el("button", {class: "quiet", onclick: guarded(async () => { const r = await fetch("/api/samples/" + sample.file); if (!r.ok) throw new Error("The sample is missing"); await take(await r.blob(), sample.file, 3); })}, "Use the sample receipt") : "", d.paper ? el("a", {href: "/api/billing/v1/papers/" + d.paper, target: "_blank"}, "See the paper") : ""),
    list("buyers", names), list("wares", items), form, out);
}

// ---------- prices ----------
function sellPrices(s) {
  const mine = s.prices.filter(p => p.unit === SELLER), now = mine.filter(p => !p.ended), old = mine.filter(p => p.ended), truck = SELLER === "transport", w = SELLS[SELLER];
  const about = p => truck ? route(p) : p.item;
  const row = p => el("tr", {}, el("td", {}, about(p)), el("td", {}, p.customer || "Any customer"), el("td", {class: "n"}, money(p.price)), el("td", {}, PRICED[p.per]), el("td", {}, p.rate + "%"), el("td", {}, lasts(p)), el("td", {}, p.ended ? `Ended ${date(p.ended)}: ${p.why}` : el("details", {}, el("summary", {}, "End"), askWhy("End it", why => call(`billing/v1/prices/${p.id}/end`, {why})))));
  const heads = [truck ? "Route" : "Goods", "Customer", "#Price", "Per", "GST", "Valid", ""];
  const f = {}, add = (k, label, attrs) => { const [l, i] = typed(label, attrs || {}); f[k] = i; return l; };
  const [perLabel, per] = choose("Price is for", Object.entries(w.per), "tonne"), [rateLabel, rate] = choose("GST rate", s.rates.map(r => [r, r + "%"]), truck ? "0" : "18");
  const hand = el("form", {class: "grid", onsubmit: guarded(async () => {
    await call("billing/v1/prices", {rows: [{unit: SELLER, ...Object.fromEntries(Object.entries(f).map(([k, i]) => [k, i.value.trim()])), valid_until: f.valid_until.value || null, per: per.value, rate: rate.value}]});
    hand.reset(); toast("The price is saved"); draw();
  })}, truck ? [add("from_place", "From (empty: any place)", {maxlength: 80}), add("to_place", "To (empty: any place)", {maxlength: 80})] : add("item", "Goods", {required: true, maxlength: 120}), add("customer", "Customer (empty: any)", {maxlength: 120}),
    perLabel, add("price", "Price without GST (₹)", {type: "number", min: "0.01", step: "0.01", required: true}), rateLabel, add("hsn", "HSN or SAC", {maxlength: 8, pattern: "\\d{4,8}", inputmode: "numeric"}), add("valid_from", "From day", {type: "date", required: true}), add("valid_until", "Until day (empty: no end)", {type: "date"}), el("button", {}, "Save this price"));
  const found = el("div", {}), file = el("input", {type: "file", accept: ".csv,.xlsx", "aria-label": "Price table", onchange: guarded(async () => {
    if (!file.files.length) return;
    const form = new FormData(); form.append("file", file.files[0], file.files[0].name); form.append("unit", SELLER);
    const {rows} = await call("billing/v1/prices/table", form), good = rows.filter(r => !r.bad);
    file.value = "";
    found.replaceChildren(el("p", {}, `${plural(good.length, ["price", "prices"])} can be saved` + (good.length < rows.length ? `, ${rows.length - good.length} not.` : ".")), grid(["Row", heads[0], "Customer", "#Price", "Per", "GST", "Valid", ""], rows.map(({row: n, values: v, bad}) => el("tr", {}, el("td", {}, n), el("td", {}, about(v)), el("td", {}, v.customer || "Any customer"), el("td", {class: "n"}, money(v.price)), el("td", {}, PRICED[v.per] || v.per), el("td", {}, v.rate ? v.rate + "%" : "–"), el("td", {}, v.valid_from ? lasts(v) : "–"), el("td", {}, bad ? [badge("stop", "Not read"), " ", bad] : badge("ok", "Can be saved"))))),
      good.length ? el("button", {onclick: guarded(async () => { const r = await call("billing/v1/prices", {rows: good.map(r => r.values)}); toast(`${plural(r.new, ["price", "prices"])} saved`); draw(); })}, "Save " + plural(good.length, ["price", "prices"])) : "");
  })});
  return el("section", {class: "card"}, el("h2", {}, "Your prices"), el("p", {class: "muted"}, "A price for one customer goes before a price for any customer. It is never changed: end it and add the new one."),
    now.length ? grid(heads, now.map(row)) : el("p", {}, "No price yet."), old.length ? el("details", {}, el("summary", {}, `Ended prices (${old.length})`), grid(heads, old.map(row))) : "",
    el("details", {open: !now.length}, el("summary", {}, "Add a price by hand"), hand),
    el("details", {}, el("summary", {}, "Upload a price table"), el("p", {class: "muted"}, "Excel (.xlsx) or CSV. Days as day/month/year. Nothing is saved before you say so."), el("div", {class: "row"}, el("label", {class: "button quiet"}, "Choose a table", file), el("a", {href: "/static/" + w.sheet, download: ""}, "Empty table to fill")), found));
}

// ---------- one bill ----------
async function pageOneBill(turn, id) {
  const b = await call("billing/v1/bills/" + id);
  if (turn !== showing) return;
  const c = b.company, r = Number(b.rate), tax = [["CGST", b.tax.cgst, r / 2], ["SGST", b.tax.sgst, r / 2], ["IGST", b.tax.igst, r]].filter(x => Number(x[1])), left = Number(b.open);
  const [dl, day] = typed("Day", {type: "date", value: TODAY, min: b.date, max: TODAY}), [al, sum] = typed("Amount (₹)", {type: "number", min: "0.01", step: "0.01", max: b.open, value: b.open}), [wl, way] = choose("How", [["bank", "Bank or UPI"], ["cash", "Cash"]], "bank"), [rl, ref] = typed("Reference of the bank", {maxlength: 80});
  const note = b.unit === "transport" && !r ? "No GST is charged on this bill. If the customer has to pay it (reverse charge), it is not worked out here." : "";
  main.replaceChildren(el("p", {class: "noprint"}, el("a", {href: "#/billing"}, "Customer Billing")), el("div", {class: "head noprint"}, el("h1", {}, b.number, " ", badge(...PAIDIN[b.state])), el("button", {class: "quiet", onclick: () => window.print()}, "Print or PDF")),
    el("article", {class: "card statement"}, el("header", {}, el("h2", {}, c.name || "Your company"), el("p", {}, [c.city, c.gstin && "GSTIN " + c.gstin, c.contact].filter(Boolean).join(", ")), el("p", {}, `Bill ${b.number}, ${date(b.date)}`)),
      b.cancelled ? el("p", {}, `Cancelled: ${b.why}`) : "", el("p", {}, "To: ", el("strong", {}, b.customer), b.gstin ? `, GSTIN ${b.gstin}` : "", b.place ? `, ${LANDS[b.place] || "state " + b.place}` : ""), b.receipt ? el("p", {}, `Lorry receipt ${b.receipt}. `, b.paper ? el("a", {class: "noprint", href: "/api/billing/v1/papers/" + b.paper, target: "_blank"}, "See the paper") : "") : "",
      el("table", {}, el("tbody", {}, el("tr", {}, el("td", {}, `${b.what}${b.hsn ? ` (HSN/SAC ${b.hsn})` : ""}`, el("br"), el("small", {}, b.how)), el("td", {class: "n"}, money(b.taxable))), tax.map(([t, x, p]) => el("tr", {}, el("td", {}, `${t} ${p}%`), el("td", {class: "n"}, money(x)))), el("tr", {class: "total"}, el("td", {}, "Total"), el("td", {class: "n"}, money(b.total))))),
      el("p", {}, `Please pay until ${date(b.due)}.`), note ? el("p", {class: "muted"}, note) : "", el("p", {class: "muted noprint"}, `Issued by ${b.by || "this computer"}. The program worked out the amount. No accountant has checked this form.`)),
    el("section", {class: "card noprint"}, el("h2", {}, "Money that came in"), el("p", {}, `${money(b.received)} came in, ${money(b.open)} is open.`),
      b.money.length ? grid(["Day", "#Amount", "How", "Reference", "By", ""], b.money.map(m => el("tr", {}, el("td", {}, date(m.date)), el("td", {class: "n"}, money(m.amount)), el("td", {}, m.way === "cash" ? "Cash" : "Bank"), el("td", {}, m.reference || "–"), el("td", {}, m.by || "–"), el("td", {}, m.gone ? `Withdrawn: ${m.why}` : el("details", {}, el("summary", {}, "Withdraw"), askWhy("Withdraw", why => call(`billing/v1/bills/${b.id}/received/${m.id}/withdraw`, {why}))))))) : "",
      left > 0 && !b.cancelled ? el("form", {class: "grid", onsubmit: guarded(async ev => { await call(`billing/v1/bills/${b.id}/received`, {date: day.value, way: way.value, amount: sum.value, reference: ref.value}); toast("Written down"); ev.target.reset(); draw(); })}, dl, al, wl, rl, el("button", {}, "The money came in")) : "", el("p", {class: "muted"}, "Write down what your bank shows."),
      !b.cancelled && !Number(b.received) ? el("details", {}, el("summary", {}, "Cancel this bill"), askWhy("Cancel it", why => call(`billing/v1/bills/${b.id}/cancel`, {why}))) : ""));
}
