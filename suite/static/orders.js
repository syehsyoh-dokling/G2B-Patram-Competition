"use strict";
// The page "POs & Contracts": the order or contract with which every purchase begins. Upload one, or write one here; then the check list and the kind of approval.
// The fields come from the module (suite/orders.py). It also decides if a delivery keeps to its order; this file only shows it.

const ORDER = {new: ["running", "Being read"], queued: ["running", "Being read"], running: ["running", "Being read"], check: ["person", "Confirm it"], open: ["ok", "Open"], closed: ["none", "Closed"], cancelled: ["none", "Cancelled"], failed: ["failed", "Not read"]};
const PO = {terms: {required: ["invoice", "eway", "lorry"], auto: false, once: false}, draft: null, ask: 0, fields: null};  // what was ticked stays until it is saved
const kindName = k => k === "contract" ? "Contract" : "Purchase order";
const poFields = async () => PO.fields = PO.fields || await call("orders/v1/fields");
const releases = () => !!FRONT.who && (FRONT.who.root || FRONT.who.pays);
const poLabel = (kind, k, label, shape) => (shape && shape.labels && shape.labels[k]) || (kind === "contract" ? label.replace(/^PO /, "Contract ") : label);
const show2 = (k, v) => /_(date|until)$/.test(k) ? date(v) : v;

// ---------- the check list and the kind of approval ----------
function termsBox(f, terms, kind) {
  const tick = (k, p) => el("label", {class: "tick"}, el("input", {type: "checkbox", checked: terms.required.includes(k), onchange: ev => { terms.required = Object.keys(f.papers).filter(x => x === k ? ev.target.checked : terms.required.includes(x)); }}), el("span", {}, p.name));
  const group = (when, title, hint) => el("fieldset", {}, el("legend", {}, title), el("p", {class: "muted"}, hint), el("div", {class: "ticks"}, Object.entries(f.papers).filter(([, p]) => p.when === when).map(([k, p]) => tick(k, p))));
  const radio = (name, on, title, hint, set, locked) => el("label", {class: "choice"}, el("input", {type: "radio", name, checked: on, disabled: locked, onchange: set}), el("span", {}, el("strong", {}, title), el("small", {}, hint)));
  return [el("section", {class: "card"}, el("h2", {}, "Good Corporate Governance check"), el("p", {}, "Tick the papers that the vendor has to hand in. If a ticked paper is missing later, the purchase counts as incomplete and its payment stays pending until every paper is there."),
    group("delivery", "With every delivery", "Send the tax invoice, e-way bill and lorry receipt in this order: one PDF or three pictures. A picture of the truck comes last, and its number plate is compared with the papers."), group("start", "Before the first payment", "Once for the whole order.")),
  el("section", {class: "card"}, el("h2", {}, "How many deliveries"), el("div", {class: "choices"},
    radio("po_once", terms.once, "One time use only", `One delivery, one invoice. A second invoice for this ${kindName(kind).toLowerCase()} is stopped.`, () => { terms.once = true; }),
    radio("po_once", !terms.once, kind === "contract" ? "Multiple times, until it expires" : "Multiple times, until the ordered quantity is complete", "Every delivery is compared with it, and all deliveries are added up.", () => { terms.once = false; }))),
  el("section", {class: "card"}, el("h2", {}, "Approval and payment"), el("div", {class: "choices"},
    radio("po_auto", terms.auto, "Auto approve and auto payment if all documents are complete", "You only see the purchases with a problem. A bill is still paid by itself only if automatic payment is on, the account is known and the limits are kept.", () => { terms.auto = true; }, !releases()),
    radio("po_auto", !terms.auto, "No auto approve", "Choose this if a person should check every purchase before it is paid.", () => { terms.auto = false; })),
    releases() ? "" : el("p", {class: "muted"}, "Only a person who may release payments can switch on auto approve."))];
}

// ---------- the first page ----------
async function pageOrders(turn, id, more) {
  if (id === "new") return pageOrderForm(turn);
  if (id === "all") return pageAllOrders(turn);
  if (/^\d+$/.test(id || "")) return pageOrder(turn, Number(id));
  const [f, x, src] = await Promise.all([poFields(), call("orders/v1/orders"), call("inbox/v1/sources").catch(() => null)]);
  const boxes = ((src && src.sources) || []).filter(s => s.kind === "email").map(s => s.address);
  if (turn !== showing) return;
  const give = (kind, text) => { const file = el("input", {type: "file", multiple: true, accept: "image/*,application/pdf", "aria-label": text, onchange: guarded(async () => {
    if (!file.files.length) return;
    const d = new FormData(); [...file.files].forEach(b => d.append("files", b, b.name)); d.append("kind", kind);
    location.hash = "#/po/" + (await call("orders/v1/orders", d)).id;
  })}); return el("label", {class: "button"}, text, file); };
  const door = (path, title, text, ...act) => { const b = el("section", {class: "door"}); b.innerHTML = `<svg viewBox="0 0 48 48" aria-hidden="true">${path}</svg>`; b.append(el("h2", {}, title), el("p", {}, text), el("div", {class: "row"}, act)); return b; };
  const contractOnce = el("fieldset", {class: "mini"}, el("legend", {}, "This contract is for"), [[true, "One time use only"], [false, "Multiple times (until it expires)"]].map(([v, t]) => el("label", {}, el("input", {type: "radio", name: "con_once", checked: PO.terms.once === v, onchange: () => { PO.terms.once = v; draw(); }}), t)),
    el("small", {}, "One time: the contract covers a single delivery. Any further delivery needs a new one."));
  const row = o => el("tr", {}, el("td", {}, el("a", {href: "#/po/" + o.id}, o.values.order_number || o.name), el("small", {}, kindName(o.kind))), el("td", {}, o.values.vendor_name || "–"), el("td", {}, o.values.order_date ? date(o.values.order_date) : "–"), el("td", {class: "n"}, o.values.grand_total ? money(o.values.grand_total) : "–"),
    el("td", {}, o.sent ? o.sent.way === "hand" ? "By hand" : "By mail" : "Not sent"), el("td", {}, poCount(o)), el("td", {}, badge(...ORDER[o.state])));
  main.replaceChildren(poTabs(""), el("div", {class: "pohead"}, el("h1", {}, "Start a Purchase Order (PO#)"), el("p", {}, "Every purchase begins with a purchase order or a contract. It is the baseline: every truck, invoice and payment is compared with it. Upload the one you have, or create a new one here, or just CC ", boxes.length ? boxes.map((a, k) => [k ? " or " : "", el("strong", {}, a)]) : el("a", {href: "#/settings/mails"}, "the mailbox of G2B"), " when you send a PO or contract to a vendor. You can also set the quality check: tick the papers that the vendor must hand in before the start or the payment.")),
    x.live ? "" : el("p", {class: "note"}, "This is the demo. It has saved answers for the ", el("a", {href: "/api/samples/purchase_order.pdf", download: true}, "sample purchase order"), " only; other papers need your own key."),
    el("div", {class: "doors"},
      door('<path d="M12 6h16l8 8v28H12zM28 6v8h8M24 36V22M18 27l6-6 6 6"/>', "Upload your PO", "Patram reads the PO number, the vendor, the articles, the prices and the terms. You confirm the important lines.", give("po", "Upload your PO"), x.live ? "" : el("button", {class: "quiet", onclick: guarded(async () => { const r = await fetch("/api/samples/purchase_order.pdf"); if (!r.ok) throw new Error("The sample is missing"); const d = new FormData(); d.append("files", await r.blob(), "purchase_order.pdf"); d.append("kind", "po"); location.hash = "#/po/" + (await call("orders/v1/orders", d)).id; })}, "Use sample")),
      door('<path d="M10 6h22v36H10zM16 14h10M16 21h10M16 28h6M30 34l10-10 4 4-10 10-5 1z"/>', "Create a new PO", "Fill in the form, print it or mail it. Show Patram a sample, and the form takes over its headings and columns.", el("a", {class: "button", href: "#/po/new"}, "Create a new PO")),
      door('<path d="M10 6h28v36H10zM16 14h16M16 20h16M16 26h9M17 35c3-5 5 3 8-1s3 2 6 0"/>', "Contract", "For a frame or rate contract. Every delivery is compared with its prices and its last day.", give("contract", "Upload a contract")),
      copyDoor(door, boxes, x.live)),
    el("details", {class: "card"}, el("summary", {}, el("h2", {}, "Or let another program send it: API")), el("p", {}, "Your purchasing or accounting software hands over a purchase order or contract by itself. It waits here for your confirmation, like an upload."),
      el("pre", {}, `curl -X POST ${location.origin}/api/purchase-orders \\\n  -H "Authorization: Bearer YOUR_KEY" \\\n  -F "files=@order.pdf" -F "kind=po"        # or kind=contract`), el("p", {class: "muted"}, "Root makes the key under ", el("a", {href: "#/settings/documents"}, "System Settings, Document Upload"), ". It can hand papers over and ask for their state, nothing else.")),
    contractOnce, ...termsBox(f, PO.terms, "po"),
    el("section", {class: "card"}, el("div", {class: "cardhead"}, el("h2", {}, "The newest orders and contracts"), el("a", {href: "#/po/all"}, `See all ${x.orders.length}`)), x.orders.length ? grid(["Number", "Vendor", "Date", "#Total", "Sent", "Deliveries", "State"], x.orders.slice(0, 5).map(row)) : el("p", {}, "None yet. From the first one on, a purchase without an order is stopped before its payment."), mustBox(x.must)));
  main.querySelector(".doors .door:nth-child(3) > .row").before(contractOnce);
  if (x.orders.some(o => ORDER[o.state][0] === "running")) again(); else later();  // a copied mail shows up without a click
}

// the fourth card: the address for the CC line, and why
function copyDoor(door, boxes, live) {
  const copy = el("button", {onclick: guarded(async () => { await navigator.clipboard.writeText(boxes[0]); toast("The address is copied. Paste it into the CC line of your mail"); })}, "Copy the address");
  const sample = el("button", {class: "quiet", onclick: guarded(async () => { const r = await call("inbox/v1/sample-order", {}); toast(r.new ? "A copy of a mail to a vendor came in. Patram is reading it" : "The sample mail is here already"); draw(); })}, "Use sample mail");
  const b = door('<path d="M6 12h36v26H6zM6 13l18 14 18-14"/>', "Copy email here", "Put this address in the CC line when you mail a PO or contract to your vendor. G2B takes the paper from the copy, Patram reads it, and it is listed here. No upload is needed.",
    boxes.length ? copy : el("a", {class: "button", href: "#/settings/mails"}, "Connect a mailbox"), live ? "" : sample);
  b.querySelector("p").after(boxes.length ? el("p", {class: "ccto"}, boxes.map(a => el("strong", {}, a.split("@")[0], el("wbr"), "@" + a.split("@")[1]))) : el("p", {class: "muted"}, "No mailbox is connected yet."),
    el("small", {}, "Known senders are filed without a click. Mail of others waits in the ", el("a", {href: "#/inbox"}, "Document Inbox"), "."));
  return b;
}

// ---------- every order and contract, whichever way it came ----------
const VIA = {upload: "Upload", form: "Written in G2B", email: "Email", api: "API", folder: "Folder", phone: "Phone"};
const SENT = {mail: "Mailed by G2B", copy: "Mailed, copy to G2B", hand: "Sent by hand", no: "Not sent"};
const FIND = {kind: "", via: "", state: "", vendor: "", sent: "", since: "", until: "", q: ""};
const poTabs = at => el("div", {class: "tabs noprint"}, [["", "Start"], ["all", "All POs & Contracts"]].map(([k, t]) => el("a", {href: "#/po" + (k && "/" + k), "aria-current": k === at ? "page" : null}, t)));

async function pageAllOrders(turn) {
  const [x, items] = await Promise.all([call("orders/v1/orders"), call("inbox/v1/items?limit=500").catch(() => [])]);
  if (turn !== showing) return;
  const all = [...items.filter(i => i.module === "orders" && i.state === "ready" && !i.known).map(i => ({href: "#/inbox", number: i.subject || "Paper in the inbox", kind: i.kinds[0] === "Contract" ? "contract" : "po", vendor: "", date: "", until: "", total: null, via: i.channel, from: i.sender || i.name, came: i.received, sent: i.mailed.length ? "copy" : "no", trips: "–", n: 0, state: "inbox"})),
    ...x.orders.map(o => ({href: "#/po/" + o.id, number: o.values.order_number || o.name.replace(/\.png$/, ""), kind: o.kind, vendor: o.values.vendor_name || "", date: o.values.order_date || "", until: o.values.valid_until || o.values.delivery_date || "", total: o.values.grand_total || null, via: o.via, from: o.came ? o.came.sender : "", came: o.created, sent: o.sent ? o.sent.way : "no", trips: poCount(o), n: o.deliveries.length, state: o.state}))];
  const says = {...Object.fromEntries(Object.entries(ORDER).map(([k, v]) => [k, v[1]])), inbox: "In the inbox"}, seen = (k, names) => [...new Set(all.map(r => r[k]).filter(Boolean))].map(v => [v, names ? names[v] : v]).sort((a, b) => a[1].localeCompare(b[1]));
  const fits = r => ["kind", "via", "vendor", "sent"].every(k => !FIND[k] || r[k] === FIND[k]) && (!FIND.state || says[r.state] === FIND.state) && (!FIND.since || r.date && r.date >= FIND.since) && (!FIND.until || r.date && r.date <= FIND.until) && (!FIND.q || [r.number, r.vendor, r.from].join(" ").toLowerCase().includes(FIND.q.toLowerCase()));
  const rows = all.filter(fits), set = (k, v) => { FIND[k] = v; draw(); }, day = (k, t) => { const i = el("input", {type: "date", value: FIND[k], onchange: () => { i.defaultValue = i.value; set(k, i.value); }}); return el("label", {}, t, i); };
  const choose = (k, t, none, list) => el("label", {}, t, el("select", {onchange: ev => set(k, ev.target.value)}, el("option", {value: ""}, none), list.map(([v, n]) => el("option", {value: v, selected: v === FIND[k]}, n))));
  const find = el("input", {type: "search", value: FIND.q, maxlength: 100, placeholder: "Number, vendor or sender", "aria-label": "Search in the orders and contracts"});
  const excel = () => {  // a table program must not take a text for a formula
    const cell = v => { const s = String(v ?? ""); return '"' + (/^[=+\-@\t\r]/.test(s) ? "'" + s : s).replace(/"/g, '""') + '"'; };
    const lines = [["Number", "Kind", "Vendor", "Order date", "Until", "Total", "Came by", "From", "Came in", "Sent to the vendor", "Deliveries", "State"], ...rows.map(r => [r.number, kindName(r.kind), r.vendor, r.date, r.until, r.total, VIA[r.via], r.from, r.came, SENT[r.sent], r.n, says[r.state]])];
    const a = el("a", {href: URL.createObjectURL(new Blob(["\ufeff" + lines.map(l => l.map(cell).join(",")).join("\r\n")], {type: "text/csv"})), download: `pos_and_contracts_${TODAY}.csv`}); a.click(); setTimeout(() => URL.revokeObjectURL(a.href), 1000);
  };
  const row = r => el("tr", {}, el("td", {}, el("a", {href: r.href}, r.number), el("small", {}, kindName(r.kind))), el("td", {}, r.vendor || "–"), el("td", {}, r.date ? date(r.date) : "–", r.until ? el("small", {}, "until " + date(r.until)) : ""), el("td", {class: "n"}, r.total ? money(r.total) : "–"),
    el("td", {}, VIA[r.via], r.from ? el("small", {}, r.from) : ""), el("td", {}, date(r.came), el("small", {}, r.came.slice(11, 16))), el("td", {}, SENT[r.sent]), el("td", {}, r.trips), el("td", {}, r.state === "inbox" ? badge("person", says.inbox) : badge(...ORDER[r.state])));
  const sum = rows.filter(r => r.kind === "po" && r.state === "open").reduce((s, r) => s + Number(r.total || 0), 0);
  main.replaceChildren(poTabs("all"), el("div", {class: "head"}, el("div", {}, el("h1", {}, "All POs & Contracts"), el("p", {class: "muted"}, "Every purchase order and contract, whichever way it came in: upload, form, email, API, folder or phone.")),
      el("div", {class: "row noprint"}, el("button", {class: "quiet", disabled: !rows.length, onclick: excel}, "Table for Excel"), el("button", {class: "quiet", onclick: () => window.print()}, "Print"))),
    el("form", {class: "row noprint filter", onsubmit: ev => { ev.preventDefault(); find.defaultValue = find.value; set("q", find.value.trim()); }}, choose("kind", "Kind", "POs and contracts", [["po", "Purchase order"], ["contract", "Contract"]]), choose("via", "Came by", "Every way", Object.entries(VIA)), choose("state", "State", "All states", [...new Set(Object.values(says))].map(s => [s, s])),
      choose("sent", "Sent to the vendor", "All", Object.entries(SENT)), choose("vendor", "Vendor", "All vendors", seen("vendor")), day("since", "Order date from"), day("until", "to"), el("label", {}, "Find", find), el("button", {class: "quiet"}, "Find"),
      Object.values(FIND).some(Boolean) ? el("button", {type: "button", class: "quiet", onclick: () => { Object.keys(FIND).forEach(k => FIND[k] = ""); draw(); }}, "Show all") : ""),
    el("p", {}, `${rows.length} of ${all.length} shown.`, sum ? ` Open purchase orders among them: ${money(sum)}.` : ""),
    rows.length ? el("div", {class: "scroll"}, el("table", {class: "log allpos"}, el("thead", {}, el("tr", {}, ["Number", "Vendor", "Order date", "Total", "Came by", "Came in", "Sent to the vendor", "Deliveries", "State"].map(h => el("th", {scope: "col", class: h === "Total" ? "n" : ""}, h)))), el("tbody", {}, rows.map(row)))) : el("p", {class: "card"}, all.length ? "Nothing fits this choice." : "None yet."));
  if (x.orders.some(o => ORDER[o.state][0] === "running")) again(); else later();
}

function poCount(o) {
  const stopped = o.deliveries.filter(d => d.stop).length;
  return !o.deliveries.length ? "None yet" : stopped ? el("span", {class: "badge stop"}, `${stopped} of ${o.deliveries.length} need you`) : String(o.deliveries.length);
}

function mustBox(m) {
  const box = el("input", {type: "checkbox", checked: m.on, disabled: !(FRONT.who && FRONT.who.root), onchange: guarded(async () => { await call("orders/v1/must", {on: box.checked}); toast(box.checked ? "Every purchase needs an order" : "Purchases without an order can be paid"); draw(); })});
  return el("label", {class: "tick must"}, box, el("span", {}, "Every purchase needs a purchase order or contract", el("small", {}, m.since ? `Counts for purchases that began after ${date(m.since)}, ${m.since.slice(11, 16)}. Only root can change this.` : "Counts from your first confirmed order on. Only root can change this.")));
}

// ---------- fields ----------
function fieldBox(kind, [k, label, type], v, shape, doubt) {
  const at = {name: k, "data-field": k, value: v[k] || "", autocomplete: "off", spellcheck: "false"}, name = poLabel(kind, k, label, shape);
  const input = type === "long" ? el("textarea", {name: k, "data-field": k, rows: k === "terms" ? 6 : 2}, v[k] || "") : el("input", {type: type === "date" ? "date" : "text", ...at, inputmode: ["amount", "percent"].includes(type) ? "decimal" : null, maxlength: type === "gstin" ? "15" : "300"});
  return el("label", {class: (type === "long" ? "long" : "") + (doubt && doubt.includes(k) ? " unsure" : "")}, el("span", {}, name), input, doubt && doubt.includes(k) ? el("small", {}, v[k] ? "Compare with the paper" : "Not read for certain: type it") : "");
}

function linesTable(f, lines, shape, change) {  // the articles; a new row appears when the last one is used
  const body = el("tbody", {}), wide = {description: "w4", hsn: "w2", quantity: "w2", unit: "w1", rate: "w2", discount: "w1", gst: "w1", amount: "w2"}, cols = f.columns.filter(([k]) => k !== "amount");
  const add = ln => {
    const tr = el("tr", {class: (ln.doubt || []).length ? "unsure" : ""}, cols.map(([k, label]) => el("td", {class: wide[k]}, el("input", {type: "text", "data-col": k, "aria-label": label, value: ln[k] || "", autocomplete: "off", inputmode: ["quantity", "rate", "discount", "gst"].includes(k) ? "decimal" : null, oninput: () => { if (tr === body.lastChild) add({}); change(); }}))),
      el("td", {class: "n sum"}, "–"), el("td", {}, el("button", {type: "button", class: "quiet", "aria-label": "Remove this line", onclick: () => { if (body.children.length > 1) tr.remove(); change(); }}, "×")));
    body.append(tr);
  };
  [...lines, {}].forEach(add);
  const names = (shape && shape.columns) || {}, short = {description: "Description", hsn: "HSN/SAC", discount: "Disc. %"};
  return {box: el("div", {class: "scroll"}, el("table", {class: "lines"}, el("thead", {}, el("tr", {}, f.columns.map(([k, label]) => el("th", {class: k === "amount" ? "n" : ""}, names[k] || short[k] || label)), el("th", {}))), body)),
    read: () => [...body.children].map(tr => Object.fromEntries([...tr.querySelectorAll("input")].filter(i => i.value.trim()).map(i => [i.dataset.col, i.value.trim()]))), rows: body};
}

function editor(f, kind, values, lines, shape, doubt, keyFirst) {  // everything that an order can carry, with its sums; -> {box, get, sum}
  const all = Object.entries(f.groups), box = el("div", {class: "poform"}), sums = el("div", {class: "sums", "aria-live": "polite"}), warn = el("div", {});
  let wait = 0, turn = 0, last = null;
  const get = () => ({kind, values: Object.fromEntries([...box.querySelectorAll("[data-field]")].map(i => [i.dataset.field, i.value.trim() || null])), lines: table.read().filter(r => Object.keys(r).length)});
  const sum = async () => {
    const mine = ++turn, x = get(), s = await call("orders/v1/sum", x);
    if (mine !== turn) return last;
    last = s;
    let n = 0;
    [...table.rows.children].forEach(tr => { tr.querySelector(".sum").textContent = [...tr.querySelectorAll("input")].some(i => i.value.trim()) ? money(s.lines[n++]) : "–"; });
    sums.replaceChildren(el("dl", {}, [["Total before tax", s.taxable], ["CGST", s.cgst], ["SGST", s.sgst], ["IGST", s.igst], ["GST", s.gst], ["Order total", s.grand_total]].filter(([, v]) => v != null).map(([a, v]) => el("div", {}, el("dt", {}, a), el("dd", {}, money(v))))));
    warn.replaceChildren(s.problems.length ? el("div", {class: "note"}, bullets(s.problems)) : "");
    return s;
  };
  const change = () => { clearTimeout(wait); wait = setTimeout(() => sum().catch(e => toast(e.message)), 400); };
  const table = linesTable(f, lines, shape, change), field = x => fieldBox(kind, x, values, shape, doubt), every = [...all.flatMap(([, g]) => g), ...f.money, ...f.printed], key = keyFirst ? f.key : [];
  const rest = all.map(([g, list]) => [g, list.filter(([k]) => !key.includes(k))]).filter(([, l]) => l.length);
  box.addEventListener("input", ev => { if (ev.target.dataset.field) change(); });
  box.append(...(keyFirst ? [el("section", {class: "card"}, el("h2", {}, "The important lines"), el("p", {class: "muted"}, "Compare them with the paper. Correct what is not right."), el("div", {class: "fields"}, key.map(k => { const [, label, type] = every.find(x => x[0] === k), side = {vendor: "Vendor", buyer: "Buyer"}[k.split("_")[0]]; return field([k, side ? `${side}: ${label.replace("Company", "name")}` : label, type]); })))] : rest.slice(0, 3).map(([g, l]) => el("section", {class: "card"}, el("h2", {}, g), el("div", {class: "fields"}, l.map(field))))),
    el("section", {class: "card"}, el("h2", {}, "Goods and services"), table.box, el("div", {class: "undertable"}, el("div", {class: "fields"}, f.money.map(field)), sums), warn),
    ...(keyFirst ? [el("details", {class: "card", open: (doubt || []).some(k => !key.includes(k))}, el("summary", {}, el("h2", {}, "All other fields")), rest.map(([g, l]) => [el("h3", {}, g), el("div", {class: "fields"}, l.map(field))]))] : rest.slice(3).map(([g, l]) => el("section", {class: "card"}, el("h2", {}, g), el("div", {class: "fields"}, l.map(field))))));
  sum().catch(() => {});
  return {box, get, sum};
}

// ---------- the order as a paper ----------
function orderSheet(f, kind, v, lines, s, shape) {
  const all = Object.fromEntries(Object.entries(f.groups)), names = {description: "Description", hsn: "HSN/SAC", quantity: "Quantity", unit: "Unit", rate: "Rate", discount: "Disc. %", gst: "GST %", amount: "Amount", ...((shape && shape.columns) || {})};
  const pairs = g => el("dl", {}, all[g].filter(([k]) => v[k]).map(([k, label]) => el("div", {}, el("dt", {}, poLabel(kind, k, label, shape)), el("dd", {}, show2(k, v[k])))));
  const cols = f.columns.map(c => c[0]).filter(k => ["description", "quantity", "rate", "amount"].includes(k) || lines.some(l => l[k])), n = k => !["description", "hsn", "unit"].includes(k);
  return el("article", {class: "posheet"}, el("h2", {}, (shape && shape.title) || kindName(kind).toUpperCase()), pairs("Order"), el("div", {class: "two"}, ["Buyer (bill to)", "Vendor"].map(g => el("section", {}, el("h3", {}, g), pairs(g)))),
    el("table", {}, el("thead", {}, el("tr", {}, el("th", {}, "No."), cols.map(k => el("th", {class: n(k) ? "n" : ""}, names[k])))), el("tbody", {}, lines.map((l, i) => el("tr", {}, el("td", {}, String(i + 1)), cols.map(k => el("td", {class: n(k) ? "n" : ""}, k === "amount" ? (l.quantity ? money(s.lines[i]) : "–") : k === "rate" ? money(l.rate) : l[k] || "")))))),
    kind === "po" ? el("dl", {class: "total"}, [["Total before tax", s.taxable], ["CGST", s.cgst], ["SGST", s.sgst], ["IGST", s.igst], ["GST", s.gst], ...f.money.map(([k, label]) => [label, v[k]]), ["Order total", v.grand_total || s.grand_total]].filter(([, x]) => x != null).map(([a, x]) => el("div", {}, el("dt", {}, a), el("dd", {}, money(x))))) : "",
    ["Delivery", "Payment and terms"].filter(g => all[g].some(([k]) => v[k])).map(g => el("section", {}, el("h3", {}, g), pairs(g))),
    el("div", {class: "signs"}, all.Approval.map(([k, label]) => el("p", {}, el("b", {}, v[k] || ""), el("span", {}, label)))), shape && shape.footer ? el("p", {class: "muted"}, shape.footer) : "");
}

// ---------- a new order ----------
async function pageOrderForm(turn) {
  const [f, forms, dir] = await Promise.all([poFields(), call("orders/v1/formats").catch(() => []), call("payments/v1/vendors").catch(() => ({vendors: []}))]);
  if (turn !== showing) return;
  const us = FRONT.company || {}, shapes = forms.filter(x => x.state === "ready");
  PO.draft = PO.draft || {values: {buyer_name: us.name || "", buyer_gstin: us.gstin || "", buyer_address: us.city || "", order_date: TODAY || new Date().toISOString().slice(0, 10)}, lines: [], shape: shapes[0] ? shapes[0].id : null};
  const form = shapes.find(x => x.id === PO.draft.shape), shape = form && form.result;
  if (shape && shape.terms.length && !PO.draft.values.terms) PO.draft.values.terms = shape.terms.join("\n");
  const ed = editor(f, "po", PO.draft.values, PO.draft.lines, shape, null, false), print = el("div", {class: "onlyprint"});
  const keep = () => { const x = ed.get(); PO.draft = {values: Object.fromEntries(Object.entries(x.values).filter(([, v]) => v)), lines: x.lines, shape: PO.draft.shape}; return x; };
  const file = el("input", {type: "file", accept: "image/*,application/pdf", "aria-label": "Sample of a purchase order", onchange: guarded(async () => { if (!file.files.length) return; keep(); const d = new FormData(); d.append("files", file.files[0], file.files[0].name); PO.ask = (await call("orders/v1/formats", d)).id; draw(); })});
  const reading = forms.find(x => ["new", "queued", "running"].includes(x.state)), asked = forms.find(x => x.id === PO.ask);
  if (asked && asked.state === "ready" && PO.draft.shape !== asked.id) { PO.ask = 0; PO.draft.shape = asked.id; return pageOrderForm(turn); }
  const vendors = dir.vendors.filter(v => v.kind !== "transport"), pick = el("select", {"aria-label": "Vendor from the directory", onchange: () => {
    const v = vendors.find(x => String(x.id) === pick.value); if (!v) return;
    keep(); Object.assign(PO.draft.values, {vendor_name: v.name, vendor_gstin: v.gstin || "", vendor_contact: v.contact || "", vendor_phone: v.phone || "", vendor_email: (v.emails || [])[0] || ""}); draw();
  }}, el("option", {value: ""}, "Fill in from the Vendor Directory"), vendors.map(v => el("option", {value: v.id}, v.name)));
  main.replaceChildren(el("div", {class: "noprint"}, el("p", {}, el("a", {href: "#/po"}, "POs & Contracts")), el("h1", {}, "Create a new PO"),
    el("section", {class: "card"}, el("h2", {}, "Your own format"), el("p", {}, "Upload a sample of the purchase order that you use today. Patram reads it, and the form and the print below take over its heading, labels, columns and terms."),
      el("div", {class: "row"}, el("label", {class: "button quiet"}, "Upload a sample format", file), samples.some(s => s.file === "purchase_order_format.pdf") ? el("button", {class: "quiet", onclick: guarded(async () => { const r = await fetch("/api/samples/purchase_order_format.pdf"); if (!r.ok) throw new Error("The sample is missing"); keep(); const d = new FormData(); d.append("files", await r.blob(), "Sample format.pdf"); PO.ask = (await call("orders/v1/formats", d)).id; draw(); })}, "Use sample") : "", forms.length ? el("select", {"aria-label": "Format", onchange: ev => { keep(); PO.draft.shape = Number(ev.target.value) || null; draw(); }}, el("option", {value: ""}, "Standard format"), shapes.map(x => el("option", {value: x.id, selected: x.id === PO.draft.shape}, x.name))) : ""),
      reading ? el("p", {class: "muted"}, `Patram is reading ${reading.name}.`) : asked && ["unread", "failed"].includes(asked.state) ? el("p", {class: "note"}, "Patram could not read the layout of this sample. The standard format is used.") : shape ? el("p", {class: "muted"}, `In use: ${form.name}. ${plural(Object.keys(shape.labels).length, ["label", "labels"])}, ${plural(Object.keys(shape.columns).length, ["column", "columns"])} and ${plural(shape.terms.length, ["term", "terms"])} taken over.${shape.extra.length ? ` Not taken over: ${shape.extra.join(", ")}.` : ""}`) : ""),
    vendors.length ? el("p", {class: "row"}, pick) : "", ed.box, ...termsBox(f, PO.terms, "po"),
    el("div", {class: "row acts"}, el("button", {onclick: guarded(async () => {
      const x = keep(), o = await call("orders/v1/written", {...x, ...PO.terms, shape: PO.draft.shape});
      PO.draft = null; PO.ask = 0; PO.send = o.id; location.hash = "#/po/" + o.id;
    })}, "Save this PO"), el("button", {class: "quiet", onclick: guarded(async () => { const x = keep(), s = await ed.sum(); print.replaceChildren(orderSheet(f, "po", x.values, x.lines.filter(l => l.description || l.rate), s, shape)); window.print(); })}, "Print"),
      el("button", {class: "quiet", onclick: () => { PO.draft = null; draw(); }}, "Empty the form"))), print);
  if (reading) { timer = setTimeout(() => { if (location.hash === "#/po/new" && !main.contains(document.activeElement)) { keep(); draw(); } else if (location.hash === "#/po/new") { main.addEventListener("focusout", () => { keep(); draw(); }, {once: true}); } }, 2500); }
}

// ---------- one order ----------
async function pageOrder(turn, id) {
  const [f, o] = await Promise.all([poFields(), call("orders/v1/orders/" + id)]);
  if (turn !== showing) return;
  const back = el("p", {class: "noprint"}, el("a", {href: "#/po"}, "POs & Contracts")), [s, text] = ORDER[o.state];
  const paper = el("div", {class: "popaper"}, Array.from({length: o.pages}, (_, k) => el("a", {href: `/api/orders/v1/orders/${id}/pages/${k + 1}`, target: "_blank"}, el("img", {src: `/api/orders/v1/orders/${id}/pages/${k + 1}`, alt: `Page ${k + 1} of ${o.name}`, loading: "lazy"}))));
  if (s === "running") { main.replaceChildren(back, el("h1", {}, o.name, " ", badge(s, text)), el("div", {class: "poside"}, paper, el("section", {class: "card"}, el("h2", {}, "Patram is reading this paper"), el("p", {}, "It reads every page twice and looks a third time where the two readings differ. This takes about a minute.")))); return again(); }
  if (["check", "failed"].includes(o.state)) {
    const r = o.read || {values: {}, lines: [], doubt: []}, ed = editor(f, o.kind, r.values, r.lines, null, r.doubt || [], true), marks = (r.doubt || []).length + r.lines.filter(l => (l.doubt || []).length).length;
    main.replaceChildren(back, el("h1", {}, "Is this right? ", el("small", {}, o.name.replace(/\.png$/, ""))), o.came ? el("p", {class: "muted"}, `${{email: "Came by mail from", api: "Handed over by the program", folder: "Came from the folder", phone: "Came from the phone of"}[o.came.way || "email"]} ${o.came.sender} on ${date(o.came.at)}${o.came.to.length ? `, as a copy of the mail to ${o.came.to.join(", ")}` : ""}.`) : "", el("div", {class: "poside"}, paper, el("div", {},
      el("p", {class: "now you"}, o.state === "failed" ? "Patram did not answer. Try again, or type the values." : r.demo ? "The demo has a saved answer for the sample only. Type the values, or use your own key." : marks ? `${plural(marks, ["place is", "places are"])} marked: the two readings differ there.` : "Both readings agree. Compare the important lines with the paper once."),
      ed.box, ...termsBox(f, PO.terms, o.kind), el("div", {class: "row acts"}, el("button", {onclick: guarded(async () => { await call(`orders/v1/orders/${id}/confirm`, {...ed.get(), ...PO.terms}); if (!o.sent) PO.send = id; draw(); })}, "Yes, this is right"),
        o.state === "failed" ? el("button", {class: "quiet", onclick: guarded(async () => { await call(`orders/v1/orders/${id}/retry`, {}); draw(); })}, "Read it again") : "", el("button", {class: "quiet", onclick: guarded(async () => { await call(`orders/v1/orders/${id}/close`, {state: "cancelled", why: "Not used"}); location.hash = "#/po"; })}, "Do not use this paper")))));
    return;
  }
  const v = o.values, bad = o.deliveries.filter(d => d.stop), rest = o.deliveries.filter(d => !d.stop), terms = {required: [...o.required], auto: o.auto, once: o.once}, sheet = orderSheet(f, o.kind, v, o.lines, o.total, o.shape);
  const trip = d => el("li", {}, el("a", {href: "#/tx/" + d.txn}, el("strong", {}, `${d.txn}  ${d.facts.invoice_number || ""}`), el("small", {}, `${d.facts.invoice_date ? date(d.facts.invoice_date) + ", " : ""}${money(d.facts.grand_total)}`)), badge(d.stop ? "stop" : d.ready ? "ok" : "running", d.stop ? "On hold" : d.ready ? "Keeps to the order" : "Being compared"), d.stop ? bullets(d.why) : "");
  main.replaceChildren(back, el("div", {class: "head noprint"}, el("h1", {}, v.order_number, " ", badge(s, text), " ", el("small", {}, `${kindName(o.kind)} for ${v.vendor_name}`)), el("div", {class: "row"}, o.state === "open" ? el("button", {onclick: () => sendDialog(o)}, o.sent ? "Send again" : "Send to the vendor") : "", el("button", {class: "quiet", onclick: () => window.print()}, "Print"), el("a", {class: "button quiet", href: `/api/orders/v1/orders/${id}/file`, target: "_blank"}, "PDF"))),
    el("p", {class: "now noprint " + (o.sent ? "done" : "you")}, o.sent ? o.sent.way === "mail" ? [`Mail to ${o.sent.vendor}, ${o.sent.email}, written on ${date(o.sent.at)}.`, " ", el("span", {id: "mailstate"})] : o.sent.way === "copy" ? `${o.came.sender} mailed it to ${o.sent.email} on ${date(o.sent.at)}, with a copy to G2B.` : `Marked as sent by hand on ${date(o.sent.at)}.` : o.deliveries.length ? "Not sent from G2B. The vendor has delivered on it already." : "The vendor does not have it yet."),
    el("div", {class: o.origin === "file" ? "poside" : "poside sheet"}, el("div", {}, o.origin === "file" ? el("div", {class: "noprint"}, paper) : "", o.origin === "file" ? el("details", {class: "card"}, el("summary", {}, el("h2", {}, "All values")), sheet) : sheet),
      el("div", {class: "noprint"},
        el("section", {class: "card"}, el("h2", {}, "Deliveries"), bad.length ? el("ul", {class: "plain trips"}, bad.map(trip)) : "", rest.length ? o.auto && bad.length + rest.length > 1 ? el("details", {}, el("summary", {}, `${plural(rest.length, ["delivery", "deliveries"])} without a problem`), el("ul", {class: "plain trips"}, rest.map(trip))) : el("ul", {class: "plain trips"}, rest.map(trip)) : "", o.deliveries.length ? "" : el("p", {}, "None yet. An invoice that names this order, or that comes from this vendor, is joined to it.")),
        papersCard(f, o.required.filter(k => f.papers[k].when === "start"), o.start, o.papers, {order: id}, "Papers before the first payment"),
        el("details", {class: "card"}, el("summary", {}, el("h2", {}, "Rules of this order")), el("p", {class: "muted"}, `${o.required.length ? "Asked for: " + o.required.map(k => f.papers[k].name.toLowerCase()).join(", ") : "No paper is asked for"}. ${o.once ? "One delivery" : "Several deliveries"}. ${o.auto ? "Auto approve" : "A person releases every payment"}.`),
          o.state === "open" ? [...termsBox(f, terms, o.kind), el("button", {onclick: guarded(async () => { await call(`orders/v1/orders/${id}/terms`, terms); toast("The rules are saved"); draw(); })}, "Save these rules"), closeForm(id)] : el("p", {}, o.why || "")))));
  if (o.sent && o.sent.way === "copy" && o.state === "open") call("payments/v1/vendors").then(r => {  // was it mailed to the vendor of the order?
    const mine = (r.vendors || r).find(d => v.vendor_gstin && d.gstin === v.vendor_gstin), host = a => a.split("@")[1], at = main.querySelector(".now");
    if (at && turn === showing && mine && mine.emails.length && !o.came.to.some(a => mine.emails.some(b => b === a || b.startsWith("@") && b.slice(1) === host(a)))) { at.className = "now noprint you"; at.append(` This is not an address of ${mine.name} in your Vendor Directory (${mine.emails.join(", ")}). Check who received the order.`); }
  }).catch(() => {});
  if (o.sent && o.sent.mail) call("passes/v1/mails/" + o.sent.mail).then(m => { const p = document.getElementById("mailstate"); if (p) p.textContent = {sent: "The mail server accepted it.", kept: "This company has no mail account yet, so the mail waits in the outbox and did not leave.", failed: "The mail did not leave. Send it again or by hand.", queued: "The mail is on its way."}[m.state] || ""; }, () => {});
  if (PO.send === id) { PO.send = 0; if (o.auto) offerAuto(); sendDialog(o); }
  if (o.papers.some(p => ["new", "queued", "running"].includes(p.state)) || o.deliveries.some(d => !d.ready)) again();
}

async function offerAuto() {  // the choice of the order works together with the rule of the company
  const r = await call("payments/v1/auto").catch(() => null);
  if (r && !r.on) toast("Automatic payment is off for the whole company. Root can switch it on under Payment Automation.");
}

function closeForm(id) {
  const why = el("input", {type: "text", maxlength: "300", placeholder: "Reason", "aria-label": "Reason"}), end = state => guarded(async () => { await call(`orders/v1/orders/${id}/close`, {state, why: why.value}); draw(); });
  return el("div", {class: "row"}, why, el("button", {class: "quiet", onclick: end("closed")}, "Close: complete"), el("button", {class: "quiet", onclick: end("cancelled")}, "Cancel this order"));
}

// ---------- send it to the vendor ----------
async function sendDialog(o) {
  const dir = await call("payments/v1/vendors").catch(() => ({vendors: []})), vendors = dir.vendors.filter(v => v.kind !== "transport"), said = el("p", {class: "refused", role: "alert", hidden: true}), box = el("dialog", {class: "sendbox", "aria-labelledby": "send_h"});
  const pick = el("select", {"aria-label": "Vendor", onchange: () => { said.hidden = true; }}, el("option", {value: ""}, vendors.length ? "Select the vendor" : "The Vendor Directory is empty"), vendors.map(v => el("option", {value: v.id}, `${v.name}${v.gstin ? ", " + v.gstin : ""}`)));
  const send = vendor => guarded(async () => {
    if (vendor && !pick.value) { pick.focus(); throw new Error("Select the vendor first"); }
    try { await call(`po/${o.id}/send`, vendor ? {vendor: Number(pick.value)} : {}); } catch (e) { if (e.status !== 409) throw e; said.textContent = e.message; said.hidden = false; return; }
    box.close(); toast(vendor ? "The mail with the order is in the outbox" : "Marked as sent by hand"); draw();
  });
  box.append(el("h2", {id: "send_h"}, "Send it to the vendor now?"), el("p", {}, `${o.values.order_number} was made out to `, el("strong", {}, o.values.vendor_name), o.values.vendor_gstin ? `, GSTIN ${o.values.vendor_gstin}` : "", ". It can only go to this vendor."),
    el("label", {class: "pickvendor"}, "Vendor", pick), said, el("div", {class: "row"}, el("button", {onclick: send(true)}, "Yes, send it by mail"), el("button", {class: "quiet", onclick: send(false)}, "Manually sent"), el("button", {class: "quiet", onclick: () => box.close()}, "Later")),
    el("p", {class: "muted"}, "The mail carries the order as a PDF and lists the papers you ticked. ", el("a", {href: "#/vendors/new", onclick: () => { WANTED = {name: o.values.vendor_name, gstin: o.values.vendor_gstin}; box.close(); }}, "Add a vendor")));
  box.addEventListener("close", () => box.remove());
  document.body.append(box); box.showModal();
}

// ---------- further papers, for an order or for one delivery ----------
function papersCard(f, asked, missing, papers, where, title) {
  if (!asked.length) return "";
  const line = k => {
    const p = f.papers[k], mine = papers.filter(x => x.kind === k), have = !missing.includes(k), file = el("input", {type: "file", multiple: true, accept: "image/*,application/pdf", "aria-label": p.name, onchange: guarded(async () => { if (!file.files.length) return; const d = new FormData(); [...file.files].forEach(b => d.append("files", b, b.name)); d.append("kind", k); for (const [a, b] of Object.entries(where)) d.append(a, b); await call("orders/v1/papers", d); draw(); })});
    return el("li", {}, el("div", {class: "paperline"}, badge(have ? "ok" : "stop", have ? "Here" : "Missing"), el("strong", {}, p.name), have ? "" : p.own ? el("small", {}, k === "bank" ? "It counts when an account of this vendor is confirmed under Supplier Payments." : k === "photo" ? "Add it as the last picture of the truck papers." : "It comes with the papers of the truck.") : el("label", {class: "button quiet"}, "Add it", file)),
      mine.map(x => el("div", {class: "handed"}, el("a", {href: `/api/orders/v1/papers/${x.id}/pages/1`, target: "_blank"}, x.name), " ", ["new", "queued", "running"].includes(x.state) ? el("small", {}, "Patram is looking at it") : x.state === "ok" ? el("small", {}, "Patram recognised it") : x.why ? el("small", {}, "Accepted by a person: " + x.why) : paperDoubt(x))));
  };
  return el("section", {class: "card"}, el("h2", {}, title), el("ul", {class: "plain papers"}, asked.map(line)));
}

function paperDoubt(x) {
  const why = el("input", {type: "text", maxlength: "300", placeholder: "Reason", "aria-label": "Reason"});
  return el("form", {class: "row", onsubmit: guarded(async () => { await call(`orders/v1/papers/${x.id}/accept`, {why: why.value}); draw(); })}, el("small", {}, x.state === "failed" || x.said === "demo" ? "Patram did not look at it. Is it the right paper?" : "Patram says that this is another kind of paper."), why, el("button", {class: "quiet"}, "It is right"), el("button", {type: "button", class: "quiet", onclick: guarded(async () => { await call(`orders/v1/papers/${x.id}/remove`, {}); draw(); })}, "Remove"));
}

// ---------- on the page of one purchase ----------
function poCard(f, p) {
  if (!p.txn || !p.order && !p.needed && !p.number && !p.person) return "";
  const reason = (button, act) => { const why = el("input", {type: "text", maxlength: "300", placeholder: "Reason", "aria-label": "Reason"}); return el("form", {class: "row", onsubmit: guarded(async () => { await act(why.value); draw(); })}, why, el("button", {class: "quiet"}, button)); };
  const fixed = k => ["used", "closed", "none"].includes(k), pick = el("select", {"aria-label": "Purchase order or contract"}, el("option", {value: ""}, "Choose the order"), p.choices.map(c => el("option", {value: c.id}, `${c.number}, ${c.vendor}`)));
  const [s, text] = !p.ready ? ["running", "Being compared"] : p.stop ? ["stop", "On hold"] : p.order ? ["ok", "Keeps to the order"] : p.person ? ["ok", "Bought without an order"] : ["none", "No order"];
  return el("section", {class: "card match " + (s === "stop" ? "stop" : ""), id: "po"}, el("div", {class: "cardhead"}, el("h2", {}, "Purchase order ", badge(s, text)), p.order ? el("a", {href: "#/po/" + p.order.id}, p.order.number) : ""),
    p.order ? el("p", {}, `${kindName(p.order.kind)} for ${p.order.vendor}. ${p.how ? p.how[0].toUpperCase() + p.how.slice(1) + "." : ""} ${p.order.once ? "It is for one delivery." : ""}`) : p.person ? el("p", {}, "Reason: " + p.how) : "",
    p.findings.length ? el("ul", {class: "plain finds"}, p.findings.map(x => el("li", {}, badge(x.accepted ? "ok" : x.stop ? "stop" : "none", x.accepted ? "Accepted" : x.stop ? "Differs" : "Note"), " ", x.text, x.accepted ? el("small", {}, "Reason: " + x.accepted) : x.stop && !fixed(x.key) && p.order && releases() ? el("details", {}, el("summary", {}, "Accept it with a reason"), reason("Accept", why => call(`orders/v1/deliveries/${p.txn}/accept`, {key: x.key, why}))) : ""))) : "",
    p.order && p.order.required.length ? papersCard(f, p.order.required.filter(k => f.papers[k].when === "delivery"), p.missing, p.papers, {txn: p.txn}, "Papers of this delivery") : "",
    p.order && p.missing.some(k => f.papers[k].when === "start") ? el("p", {}, "Papers of the order itself are missing too. ", el("a", {href: "#/po/" + p.order.id}, "Add them there")) : "",
    p.ready && !p.order && !p.person ? el("div", {class: "row"}, p.choices.length ? [pick, el("button", {onclick: guarded(async () => { if (!pick.value) throw new Error("Choose the order first"); await call(`orders/v1/deliveries/${p.txn}/order`, {order: Number(pick.value)}); draw(); })}, "This is the order")] : "", el("a", {class: "button quiet", href: "#/po"}, "Add a purchase order")) : "",
    p.ready && !p.order && !p.person && releases() ? el("details", {}, el("summary", {}, "This purchase has no order"), reason("Accept without an order", why => call(`orders/v1/deliveries/${p.txn}/order`, {order: null, why}))) : "",
    p.order || p.person ? el("details", {}, el("summary", {}, "Another order"), el("p", {class: "row"}, el("button", {class: "quiet", onclick: guarded(async () => { await call(`orders/v1/deliveries/${p.txn}/unlink`, {}); draw(); })}, "Take it off this order"))) : "");
}
