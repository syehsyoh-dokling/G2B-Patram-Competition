"use strict";
// The look of single pages: the mail room, the gate, the board of arrivals, the monitor, the cabinet, the talk with Patram, the checked invoices and the lanes of all purchases.
// The pages themselves (home.js, camera.js, arrivals.js, archive.js, app.js) read the data and hold the actions; here stands only how they are laid out.

const LOOK = {letter: 0, shot: 0};  // the letter and the picture that are open; kept while the page redraws
const SIGNS = {manual: "M4 4h11v16H4zM7 8h5M7 12h5M18 8v8M15.500 13.500l2.500 2.500 2.500-2.500", email: "M3 6h18v12H3zM3 7l9 7 9-7", folder: "M3 6h6l2 2h10v11H3z", phone: "M8 3h8v18H8zM11 18h2", owner: "M4 20V9l8-5 8 5v11M9 20v-6h6v6", driver: "M12 4a8 8 0 100 16 8 8 0 000-16zM12 10v10M4.500 11h15", guard: "M12 3l8 3v6c0 5-4 8-8 9-4-1-8-4-8-9V6z", purchase: "M5 4h14v16H5zM9 9h6M9 13h6", other: "M4 12h16"};
const signOf = k => drawing(`<svg viewBox="0 0 24 24" class="sig" aria-hidden="true"><path d="${SIGNS[k] || SIGNS.other}"/></svg>`);

// ---------- the mail room: the letters at the left, the open one at the right ----------
function mailroom(items, card) {
  const box = el("div", {class: "mailroom"});
  const show = () => {
    const now = items.find(x => x.id === LOOK.letter) || items.find(x => ["ready", "unclear"].includes(x.state)) || items[0];
    const line = x => el("li", {class: ["ready", "unclear"].includes(x.state) ? "new" : ""}, el("button", {type: "button", "aria-current": x === now ? "true" : null, onclick: () => { LOOK.letter = x.id; show(); }}, signOf(x.channel),
      el("span", {}, el("strong", {}, x.subject || x.name || "No subject"), el("small", {}, `${x.name || x.sender}, ${plural(x.pages, ["page", "pages"])}`), badge(...STATE[x.state])), el("time", {datetime: x.received}, x.received.slice(0, 10) === TODAY ? x.received.slice(11, 16) : date(x.received).replace(/ \d{4}$/, ""))));
    box.replaceChildren(el("ul", {class: "post", "aria-label": "Letters"}, items.map(line)), el("ul", {class: "desk-top"}, card(now)));
  };
  show();
  return box;
}

// ---------- the gate: three lanes ----------
async function gateLanes(mine) {
  const trips = await call("freight/v1/trips?limit=0").catch(() => []), at = new Map(trips.map(t => [t.txn, t]));
  const slip = l => { const t = at.get(l.txn_id); return el("li", {}, el("a", {href: "#/tx/" + l.txn_id}, t && t.vehicle ? el("b", {class: "plate"}, t.vehicle) : el("strong", {}, "Number not certain"), el("small", {}, l.txn_id + (t && t.invoice ? ", invoice " + t.invoice : "")), el("span", {}, l.title || ""))); };
  const lane = (key, name, text, states) => { const list = mine.filter(l => states.includes(l.status)); return el("section", {class: "lane " + key}, el("h2", {}, name, el("b", {}, String(list.length))), list.length ? el("ul", {}, list.map(slip)) : el("p", {}, text)); };
  return el("div", {class: "lanes"}, lane("go", "Go", "No truck has passed yet.", ["ok"]), lane("look", "A person must look", "Nobody has to look.", ["person", "running", "failed"]), lane("halt", "Hold", "No truck is stopped.", ["stop"]));
}

// ---------- the checked invoices: one strip each, with a field for every value ----------
const READS = new Map();
async function invoiceStrips(mine) {
  const reads = await Promise.all(mine.slice(0, 30).map(async l => {
    if (READS.has(l.record_id)) return READS.get(l.record_id);
    const r = await call("invoices/v1/records/" + l.record_id).catch(() => null);
    if (r && r.state === "ready") READS.set(l.record_id, r);
    return r;
  }));
  return el("ul", {class: "strips"}, mine.map((l, k) => {
    const f = reads[k] && reads[k].result && reads[k].result.fields || [], v = n => { const x = f.find(y => y.field === n); return x && x.value; }, n = s => f.filter(x => FIELD[x.status] === s).length;
    return el("li", {class: l.status}, el("a", {href: "#/tx/" + l.txn_id}, el("span", {}, el("strong", {}, v("invoice_number") || l.txn_id), el("small", {}, [v("supplier_name") || v("seller_name"), l.txn_id].filter(Boolean).join(", "))), el("b", {}, money(v("grand_total"))),
      f.length ? el("span", {class: "cells"}, el("span", {"aria-hidden": "true"}, f.map(x => el("i", {class: FIELD[x.status] || "person", title: x.field.replaceAll("_", " ")}))), el("small", {}, `${n("ok")} of ${f.length} values accepted`)) : el("span", {}), el("em", {}, {ok: "Approved", stop: "Stopped", person: "Look at it", running: "Being read", failed: "Not read"}[l.status]), el("small", {class: "said"}, l.summary || "")));
  }));
}
const specimen = () => el("div", {class: "specimen", "aria-hidden": "true"}, el("p", {}, "Tax invoice"), [["GSTIN of the seller", "check digit fits"], ["Taxable value", "adds up"], ["IGST 18%", "worked out again"], ["Invoice total", "adds up"], ["Seen before", "no"]].map(([a, b]) => el("div", {}, el("span", {}, a), el("i", {}), el("b", {}, b))));

// ---------- a ticket for each truck that may drive ----------
function ticket(p, state, again_) {
  const newest = p.mails.at(-1), last = p.mails.filter(m => newest && m.batch === newest.batch), fact = (a, b) => b ? el("div", {}, el("dt", {}, a), el("dd", {}, b)) : "";
  return el("li", {class: "ticket " + (p.outcome || "").toLowerCase()}, el("div", {class: "body"}, el("header", {}, el("b", {class: "plate"}, p.vehicle || "Not certain"), state(p), tripLink(p.txn)),
      el("dl", {}, fact("Tax invoice", p.invoice), fact("E-way bill until", p.until && date(p.until)), fact("Packages", p.packages), fact("At the gate", p.arrived && `${date(p.arrived)}${p.arrived.length > 10 ? ", " + p.arrived.slice(11, 16) : ""}`)),
      p.said ? el("p", {}, p.said + ".") : "", p.text && p.mails.some(m => m.kind === "go") ? el("details", {}, el("summary", {}, "The message"), el("p", {class: "answer"}, p.text), by(p.written)) : "", again_),
    el("div", {class: "stub"}, el("h3", {}, last.length ? "Who was told" : "Nobody was told"), el("ul", {}, last.map(m => el("li", {title: [m.email, m.why].filter(Boolean).join(". ")}, signOf(m.role), el("span", {}, el("strong", {}, m.name), el("small", {}, m.email)), badge(...MAIL[m.state]))))));
}

// ---------- the monitor of the gate camera ----------
function monitor(seen, card, film) {
  const box = el("div", {class: "monitor"});
  const show = () => {
    const now = seen.find(x => x.id === LOOK.shot) || seen.find(x => x.state === "truck" && !x.txn) || seen[0], pic = x => `/api/camera/v1/sightings/${x.id}/camera.jpg`;
    const info = card(now); info.querySelector("a").remove();
    box.replaceChildren(el("figure", {class: "screen"}, el("a", {href: pic(now), target: "_blank"}, el("img", {src: pic(now), alt: `Picture of the camera, ${now.at.replace("T", " ")}`})),
        el("figcaption", {}, el("span", {}, now.source), el("time", {}, now.at.replace("T", "  ")), now.plate && now.plate.state === "sure" ? el("b", {class: "plate"}, now.plate.value) : "")),
      el("ul", {class: "atshot"}, info),
      el("ul", {class: "reel", "aria-label": "Pictures"}, seen.map(x => el("li", {}, el("button", {type: "button", "aria-current": x === now ? "true" : null, "aria-label": `${x.source}, ${x.at.replace("T", " ")}`, onclick: () => { LOOK.shot = x.id; show(); }}, el("img", {src: pic(x), alt: "", loading: "lazy"}), el("small", {}, x.at.slice(11, 16)), x.state === "truck" && !x.txn ? el("i", {}) : "")))));
  };
  if (seen.length) show(); else box.append(el("figure", {class: "screen empty"}, film || el("p", {}, "No picture yet. Add one below, or use the sample.")));
  return box;
}

// ---------- vendors: a card for each company ----------
const initials = name => name.replace(/\(.*?\)/g, "").split(/\s+/).filter(Boolean).slice(0, 2).map(w => w[0].toUpperCase()).join("");
function vendorCard(v, kinds) {
  const a = v.account;
  return el("li", {class: v.kind}, el("a", {href: "#/vendors/" + v.id}, el("b", {class: "mono", "aria-hidden": "true"}, initials(v.name)), el("strong", {}, v.name), el("small", {}, kinds[v.kind]),
    el("dl", {}, v.gstin ? [el("dt", {}, "GSTIN"), el("dd", {}, v.gstin)] : "", el("dt", {}, "Email"), el("dd", {}, v.emails.join(", ") || "None yet"), el("dt", {}, "Paid"), el("dd", {}, `${money(v.paid_sum)} for ${plural(v.bills, ["bill", "bills"])}`)),
    el("p", {class: "lock " + (a ? "ok" : v.proof_state === "reading" ? "running" : "person")}, el("span", {}, a ? `Account ending ${a.account.slice(-4)}` : v.proof_state === "reading" ? "Patram reads the passbook" : "Bank account missing"), el("small", {}, a ? `Confirmed on ${date(a.confirmed)}` : "Its bills wait before the payment"))));
}

// ---------- transport: every trip as a stretch of road ----------
function tripRoad(j, pays) {
  const v = j.read || {}, x = j.result || {}, [s, text] = owed(j, pays);
  return el("li", {class: s}, el("a", {href: "#/freight/" + j.id}, el("div", {class: "way2"}, el("strong", {}, v.from_place || "Not read"), el("span", {}, el("b", {class: "plate"}, j.vehicle || "–"), el("small", {}, kg(v.weight_kg))), el("strong", {}, v.to_place || "Not read")),
    el("div", {class: "cost"}, el("b", {}, x.amount ? money(x.amount) : "No price"), el("small", {}, x.rate ? `${money(x.rate.price)} ${PER[x.rate.per]}` : "Agreed price missing")),
    el("div", {class: "who2"}, el("span", {}, v.transporter || "Company not read"), el("small", {}, `${j.txn}, ${date(j.arrived)}${v.receipt_number ? ", " + v.receipt_number : ""}`)), badge(s, text || WORD[s])));
}

// ---------- billing: what is open, and the counterfoils of the bill book ----------
function owedBar(live, late, sum) {
  const got = sum(live, "received"), lateSum = sum(late, "open"), open = sum(live, "open") - lateSum, all = got + open + lateSum || 1;
  return el("div", {class: "owedbar"}, el("div", {class: "bar", "aria-hidden": "true"}, [["got", got], ["open", open], ["late", lateSum]].filter(x => x[1] > 0).map(([k, n]) => el("i", {class: k, style: `flex:${n / all}`}))),
    el("dl", {}, [["got", "Came in", got], ["open", "Open", open], ["late", "Late", lateSum]].map(([k, t, n]) => el("div", {class: k}, el("dt", {}, t), el("dd", {}, money(n))))));
}
const counterfoil = b => el("li", {class: b.state}, el("a", {href: "#/billing/" + b.id}, el("span", {}, el("small", {}, b.number), el("strong", {}, b.customer), el("small", {}, b.what)), el("span", {}, el("b", {}, money(b.total)), Number(b.open) && Number(b.open) !== Number(b.total) ? el("small", {}, `${money(b.open)} open`) : "", badge(...PAIDIN[b.state]), el("small", {}, b.state === "paid" ? date(b.date) : `until ${date(b.due)}`))));

// ---------- the books ----------
function journalBook(r) {  // one voucher after the other, the credit side set in
  const p = r.parts[0], vouchers = [];
  for (const {c} of p.rows) { const last = vouchers.at(-1); if (last && last.id === c[1] && last.what === c[2]) last.lines.push(c); else vouchers.push({id: c[1], day: c[0], what: c[2], name: c[3], number: c[4], note: c[8], part: c[9], lines: [c]}); }
  const amount = x => typeof x === "number" ? rupees(x) : "";
  return el("div", {class: "scroll"}, el("table", {class: "journal"}, el("thead", {}, el("tr", {}, ["Day", "Account", "Debit", "Credit"].map((h, k) => el("th", {scope: "col", class: k > 1 ? "n" : ""}, h)))), vouchers.map(v => el("tbody", {}, v.lines.map((c, k) => el("tr", {}, k ? "" : el("td", {rowspan: v.lines.length + 1, class: "day"}, v.day ? [el("b", {}, date(v.day).replace(/ \d{4}$/, "")), el("small", {}, v.day.slice(0, 4))] : ""), el("td", {class: typeof c[7] === "number" ? "cr" : ""}, c[5]), el("td", {class: "n"}, amount(c[6])), el("td", {class: "n"}, amount(c[7])))),
    el("tr", {class: "why2"}, el("td", {colspan: 3}, /^TX-\d+$/.test(v.id) ? el("a", {href: "#/tx/" + v.id}, v.id) : v.id, !v.id ? "" : `: ${[v.what, v.name, v.number, v.note].filter(Boolean).join(", ")}. ${v.part}`))))));
}
function keyFigures(r) {  // the sums of a statement, large; the age of what is open, as bars
  const age = r.parts.find(p => p.title === "By age");
  if (age) { const rows = age.rows.filter(x => x.k !== "total"), top = Math.max(1, ...rows.map(x => Number(x.c[1]) || 0)); return el("div", {class: "ages"}, rows.map(x => el("div", {}, el("span", {}, x.c[0]), el("i", {style: `width:${Math.max(0.4, 100 * (Number(x.c[1]) || 0) / top)}%`}), el("b", {}, rupees(x.c[1]))))); }
  const sums = r.parts.flatMap(p => p.rows.filter(x => x.k === "total" && x.c.length === 2 && typeof x.c[1] === "number").map(x => [x.c[0] === "Total" ? p.title : x.c[0], x.c[1]])).slice(0, 3);
  return sums.length > 1 ? el("dl", {class: "keys"}, sums.map(([t, n]) => el("div", {class: n < 0 ? "minus" : ""}, el("dt", {}, t), el("dd", {}, (n < 0 ? "−₹" : "₹") + rupees(Math.abs(n)))))) : "";
}
function gstChart(r) {  // tax on sales against credit from bills, month by month
  const rows = r.parts[0].rows.filter(x => /^\d{4}-\d\d$/.test(x.c[0])), top = Math.max(1, ...rows.flatMap(x => [x.c[2], x.c[3]]));
  if (!rows.length) return "";
  const bar = (k, n, t) => el("div", {class: k, title: `${t}: ${rupees(n)}`}, el("small", {}, n ? Math.round(n).toLocaleString("en-IN") : ""), el("i", {style: `height:${150 * n / top}px`}));
  return el("figure", {class: "gst"}, el("figcaption", {}, el("span", {class: "out"}, "GST on sales"), el("span", {class: "in2"}, "New credit from bills")), el("ol", {}, rows.map(x => el("li", {}, el("div", {}, bar("out", x.c[2], "GST on sales"), bar("in2", x.c[3], "New credit from bills")), el("strong", {}, monthName(x.c[0]).replace(/ \d{4}$/, "")), el("span", {}, x.c[5] ? `₹${rupees(x.c[5])} to pay in cash` : `₹${rupees(x.c[7])} credit left`)))));
}

// ---------- reports ----------
function moneyFlow(t, checks) {
  const line = (name, due, paid) => el("div", {class: "flow1"}, el("strong", {}, name), el("div", {class: "tube", "aria-hidden": "true"}, el("i", {style: `width:${due ? Math.min(100, 100 * paid / due) : 0}%`})), el("span", {}, `${money(paid)} paid of ${money(due)}`));
  const n = t.states, parts2 = [["done", "Finished", n.done], ["running", "On the way", n.running + n.next], ["you", "Need a person", n.you + n.transport], ["held", "On hold", n.held]];
  return el("section", {class: "balance"}, el("div", {}, el("h2", {}, "Is the money the same everywhere?"), el("ul", {class: "same3"}, checks.map(c => el("li", {class: c.ok ? "ok" : c.ok === false ? "stop" : "person"}, el("div", {class: "trio", "aria-hidden": "true"}, ["Payments", "Journal", "Report"].map((x, k) => [k ? el("i", {}, c.ok ? "=" : c.ok === false ? "≠" : "?") : "", el("b", {}, x)])), el("p", {}, badge(c.ok ? "ok" : c.ok === false ? "stop" : "person", c.ok ? "Fits" : c.ok === false ? "Does not fit" : "Not compared"), " ", c.text), c.wrong.length ? el("small", {}, c.wrong.slice(0, 5).join("; ") + (c.wrong.length > 5 ? `; and ${c.wrong.length - 5} more` : "")) : "")))),
    el("div", {}, el("h2", {}, "How far the purchases are"), el("div", {class: "states"}, parts2.map(([k, name, v]) => el("span", {class: k + (v ? "" : " zero")}, el("b", {}, String(v)), name))), line("Goods", t.amount, t.paid), line("Transport", t.transport, t.transport_paid)));
}
function bankPages(x) {  // the payments as a bank writes them: day after day
  const byDay = Object.entries(x.rows.reduce((a, r) => { (a[r.day] = a[r.day] || []).push(r); return a; }, {})).sort((a, b) => a[0] < b[0] ? 1 : -1);
  return el("div", {class: "passbook"}, byDay.map(([d, rows]) => el("section", {}, el("h2", {}, date(d), el("span", {}, money(rows.filter(r => r.state === "paid").reduce((a, r) => a + Number(r.amount), 0)))), el("ul", {}, rows.map(r => el("li", {}, el("i", {class: r.kind, "aria-hidden": "true"}), el("div", {}, el("strong", {}, r.party || "–"), el("small", {}, [x.kinds[r.kind], r.number, r.txn].filter(Boolean).join(", ")), r.why ? el("small", {}, r.why) : ""),
    el("div", {}, badge(STANDS_TONE[r.state], x.states[r.state]), el("small", {}, r.reference || "No bank reference yet")), el("b", {}, money(r.amount)), r.txn ? el("a", {href: "#/tx/" + r.txn}, "Open") : ""))))));
}

// ---------- settings ----------
const letterhead = c => el("aside", {class: "letterhead", "aria-label": "How it looks"}, el("div", {class: "sheet2"}, el("b", {id: "lh_name"}, c.name || "Your company"), el("p", {id: "lh_about"}, c.about || ""), el("p", {id: "lh_line"}, [c.city, c.gstin && "GSTIN " + c.gstin, c.contact].filter(Boolean).join(", ")), el("hr", {}), el("i", {}), el("i", {}), el("i", {class: "short"})), el("p", {class: "muted"}, "This name stands on the first page, on your bills to customers and on every statement."));
function liveLetterhead() {
  const set = () => { const v = k => document.getElementById("c_" + k).value.trim(); document.getElementById("lh_name").textContent = v("name") || "Your company"; document.getElementById("lh_about").textContent = v("about"); document.getElementById("lh_line").textContent = [v("city"), v("gstin") && "GSTIN " + v("gstin").toUpperCase(), v("contact")].filter(Boolean).join(", "); };
  return ev => { if (ev.target.id.startsWith("c_")) set(); };
}
const pathOf = k => el("span", {class: "path " + k, "aria-hidden": "true"}, [["This computer", ""], ...(k === "demo" ? [["Saved answers", "in"]] : k === "own" ? [["Your GPU", "in"]] : [["Internet", "out"], ["BharatGen", "out"]])].map(([t, c], i) => [i ? el("i", {}) : "", el("b", {class: c}, t)]));
const LAYERS = [["Papers come in", ["inbox", "camera", "passes"]], ["Patram and the rules check them", ["trucks", "invoices", "library"]], ["Money and books", ["books", "payments", "freight", "billing", "ledger"]], ["What carries all of it", ["transactions", "patram", "bank"]]];
const odds = main_ => { const m = main_.replaceAll(",", "").match(/^([\d.]+) of ([\d.]+)$/), p = /%$/.test(main_) ? parseFloat(main_) : m ? 100 * m[1] / m[2] : null; return p == null ? "" : el("div", {class: "odds", "aria-hidden": "true"}, el("i", {style: `width:${p ? Math.max(p, 0.4) : 0}%`})); };
