"use strict";
// The accounts of the shop: one table of all entries, the statements for the owner, the bank and the tax office, and the entries that no paper shows.
let PERIOD = "", MARGIN = 30, UNIT = "", SHEET = null;
const rupees = x => x == null ? "not available" : typeof x === "number" ? x.toLocaleString("en-IN", {minimumFractionDigits: 2, maximumFractionDigits: 2}) : x;
const monthName = p => /-(0[1-9]|1[0-2])$/.test(p) && Number(p.slice(5)) !== (Number(p.slice(2, 4)) + 1) % 100 ? new Date(p + "-01T00:00").toLocaleDateString("en-GB", {month: "long", year: "numeric"}) : "Year " + p;

async function pageLedger(turn, id) {
  const s = await call("ledger/v1/state");
  if (!s.periods.includes(PERIOD)) PERIOD = s.periods[0];
  const own = ["enter", "upload", ...(s.units.goods ? ["bills"] : []), ...(s.root ? ["letter"] : [])], key = own.includes(id) || s.reports[id] ? id : "table";
  const r = own.includes(key) ? null : await call(`ledger/v1/reports/${key}?period=${PERIOD}&margin=${MARGIN}`);
  if (turn !== showing) return;
  const group = r ? r.group : key;
  const period = el("select", {"aria-label": "Month or year", onchange: () => { PERIOD = period.value; draw(); }}, s.periods.map(p => el("option", {value: p, selected: p === PERIOD}, monthName(p))));
  const q = `?period=${PERIOD}&margin=${MARGIN}`, down = (path, text) => el("a", {class: "button quiet", href: `/api/ledger/v1/reports/${path}${q}`, download: ""}, text);
  main.replaceChildren(el("div", {class: "head"}, el("div", {}, el("h1", {}, ledgerPage(key)[0]), el("p", {class: "muted noprint"}, s.root ? "Every bill, payment, sale and expense of all parts stands once in one journal. All statements are worked out from it." : `You see the entries of: ${Object.values(s.units).join(", ")}. The journal of the whole company belongs to the root account.`)),
      r ? el("div", {class: "row noprint"}, period, down(key + "/csv", "CSV"), down(key + "/xlsx", "Excel"), down(group + "/xlsx", `Excel: all ${s.groups[group].toLowerCase()}`), el("button", {class: "quiet", onclick: () => window.print()}, "Print or PDF")) : ""),
    el("div", {class: ledgerPage(key)[1] ? "stated" : ""}, ledgerTabs(key, s), el("div", {}, ...(r ? [sheet(r, s)]
      : key === "enter" ? enterPage(s) : key === "upload" ? uploadPage(s) : key === "bills" ? billsPage(s) : letterPage(s)))));
  if (key !== "upload") later();
}

function sheet(r, s) {
  const number = x => typeof x === "number" || x === null;
  const table = p => {
    const right = p.columns.map((_, k) => p.rows.some(y => typeof y.c[k] === "number"));
    const cell = (x, k) => el("td", {class: right[k] ? "n" + (x === null ? " none" : "") : ""}, k === 1 && /^TX-\d+$/.test(x) ? el("a", {href: "#/tx/" + x}, x) : number(x) ? rupees(x) : k === 0 && /^\d{4}-\d\d-\d\d$/.test(x) ? date(x) : k === 0 && /^\d{4}-\d\d$/.test(x) ? monthName(x) : x);
    return el("section", {}, p.title ? el("h2", {}, p.title) : "", p.rows.length ? el("div", {class: "scroll"}, el("table", {}, el("thead", {}, el("tr", {}, p.columns.map((c, k) => el("th", {class: right[k] ? "n" : ""}, c)))), el("tbody", {}, p.rows.map(y => el("tr", {class: y.k}, y.c.map(cell)))))) : el("p", {class: "muted"}, "None."));
  };
  const margin = el("input", {type: "number", min: 0, max: 100, value: MARGIN, "aria-label": "Margin of the bank in percent", onchange: () => { MARGIN = Math.min(100, Math.max(0, Number(margin.value) || 0)); draw(); }});
  const empty = !s.entries;
  return el("article", {class: "card statement"}, el("header", {}, el("h2", {}, r.title), el("p", {}, r.company.name || "Shop", r.company.gstin ? `, GSTIN ${r.company.gstin}` : ", GSTIN not entered"), el("p", {}, `${date(r.from)} to ${date(r.to)}`)),
    empty ? el("p", {}, "There is no entry yet. ", el("a", {href: "#/accounts/enter"}, "Enter the opening balances")) : "",
    r.checks.map(([t, ok]) => el("p", {}, badge(ok ? "ok" : "stop", ok ? "Checked" : "Does not fit"), " ", t)), r.group === "books" && r.key !== "table" ? keyFigures(r) : "", r.key === "table" && r.parts.length === 1 && r.parts[0].columns.length === 10 && r.parts[0].rows.length ? journalBook(r) : r.parts.map(table),
    r.key === "stock" ? el("label", {class: "row noprint"}, "Margin of your bank, in %", margin) : "", el("h3", {}, "Notes"), el("ul", {class: "notes"}, r.notes.map(n => el("li", {}, n))));
}

// ---------- which part of the company ----------
function unitPick(s) {
  const all = Object.entries(s.units);
  if (!s.units[UNIT]) UNIT = "";
  if (all.length < 2) return "";
  const pick = el("select", {onchange: () => { UNIT = pick.value; }}, [["", "The usual part for this kind of entry"], ...all].map(([v, t]) => el("option", {value: v, selected: v === UNIT}, t)));
  return el("section", {class: "card"}, el("label", {class: "row"}, "These entries belong to", pick), el("p", {class: "muted"}, "Usual: buying and selling goods is the warehouse, all else is operations."));
}

// ---------- a table of income and expenses ----------
function uploadPage(s) {
  const file = el("input", {type: "file", accept: ".csv,.xlsx", "aria-label": "Table of income and expenses", onchange: guarded(async () => {
    if (!file.files.length) return;
    const f = new FormData(); f.append("file", file.files[0], file.files[0].name);
    SHEET = {...await call("ledger/v1/import", f), name: file.files[0].name}; draw();
  })});
  const start = el("section", {class: "card"}, el("h2", {}, "Upload income and expenses"), el("p", {}, "Excel (.xlsx) or CSV, for example from your bank. The first rows must name the columns: Date, Money in, Money out; if you have them also What for, Cash or bank, Name, Note, GST rate. Days as day/month/year."),
    el("div", {class: "row"}, el("label", {class: "button"}, "Choose a table", file), el("a", {href: "/static/money_table.csv", download: ""}, "Empty table to fill")));
  if (!SHEET) return [start];
  const rows = SHEET.rows.map(r => {
    const what = el("select", {"aria-label": `What was row ${r.row} for?`}, [["", "Choose"], ...Object.entries(r.in ? s.import.in : s.import.out)].map(([v, t]) => el("option", {value: v, selected: v === r.what}, t))), rate = el("select", {"aria-label": "GST rate of row " + r.row}, [["", "GST rate"], ...s.rates.map(x => [x, x + "%"])].map(([v, t]) => el("option", {value: v, selected: v === r.rate}, t)));
    const tick = el("input", {type: "checkbox", "aria-label": "Enter row " + r.row, checked: !r.bad.length && !r.twin && !!r.what, disabled: !!r.bad.length}), look = () => { rate.hidden = what.value !== "sale"; };
    what.addEventListener("change", () => { look(); tick.checked = !r.bad.length && !!what.value; count(); }); tick.addEventListener("change", () => count()); look();
    return {r, what, rate, tick};
  });
  const go = el("button", {onclick: guarded(async () => {
    const out = {};
    for (const {r, what, rate, tick} of rows.filter(x => x.tick.checked)) {
      if (!what.value) { what.focus(); throw new Error(`Row ${r.row}: choose what it was for`); }
      if (what.value === "sale" && rate.value === "") { rate.focus(); throw new Error(`Row ${r.row}: choose the GST rate`); }
      const x = {date: r.date, way: r.way, party: r.party, note: r.note, unit: UNIT}, cost = s.expenses.includes(what.value);
      out[r.row] = what.value === "sale" ? {...x, kind: "sale", rate: Number(rate.value), [r.way]: r.amount} : cost ? {...x, kind: "expense", account: what.value, amount: r.amount, note: [r.party, r.note].filter(Boolean).join(", ").slice(0, 200)} : {...x, kind: what.value, amount: r.amount};
    }
    const done = await call("ledger/v1/entries/many", {file: SHEET.file, rows: out});
    toast(`${plural(done.entered, ["row", "rows"])} entered` + (done.before ? `, ${done.before} were in the books already` : "")); SHEET = null; location.hash = "#/accounts/table";
  })});
  const count = () => { const n = rows.filter(x => x.tick.checked).length; go.textContent = "Enter " + plural(n, ["row", "rows"]); go.disabled = !n; };
  count();
  return [start, unitPick(s), el("section", {class: "card"}, el("h2", {}, SHEET.name), el("p", {class: "muted"}, "Nothing is entered yet. Choose what each row was for. A row that looks entered already is not ticked: payments made in G2B and bills to customers enter the journal by themselves."),
    grid(["", "Row", "Day", "#Money in", "#Money out", "What for", "Name and note", ""], rows.map(({r, what, rate, tick}) => el("tr", {}, el("td", {}, tick), el("td", {}, r.row), el("td", {}, r.date ? date(r.date) : "–"), el("td", {class: "n"}, r.in ? money(r.amount) : ""), el("td", {class: "n"}, r.in ? "" : money(r.amount)), el("td", {}, what, rate, r.said && !r.what ? el("small", {style: "display:block"}, `In the table: ${r.said}`) : ""), el("td", {}, [r.party, r.note].filter(Boolean).join(", ")), el("td", {}, r.bad.length ? [badge("stop", "Cannot be entered"), " ", r.bad.join("; ")] : r.twin ? badge("person", "Looks entered already") : r.way === "cash" ? "Cash" : "Bank")))),
    el("div", {class: "row"}, go, el("button", {class: "quiet", onclick: () => { SHEET = null; draw(); }}, "Put the table away")))];
}

// ---------- what no paper shows ----------
function enterPage(s) {
  const num = (id, label, hint) => input(id, label, "", {type: "number", min: 0, step: "0.01", inputmode: "decimal"}, hint), n = id => Number(val(id) || 0);
  const day = id => input(id, "Day", s.today, {type: "date", max: s.today, required: true});
  const pick = (id, label, options) => el("div", {class: "in"}, el("label", {for: id}, label), el("select", {id}, options.map(([v, t]) => el("option", {value: v, selected: v === 18}, t)))), ways = [["cash", "Cash"], ["bank", "Bank or UPI"]];
  const save = body => guarded(async () => { await call("ledger/v1/entries", {...body(), unit: UNIT, once: crypto.randomUUID()}); main.querySelectorAll("input").forEach(x => { x.value = x.defaultValue; }); toast("Entered"); draw(); });
  const names = {cash: "Cash in hand", bank: "Money at the bank", stock: "Goods in stock, at cost", receivables: "Customers owe you", equipment: "Equipment, furniture, vehicles", deposits: "Deposits paid", term_loan: "Bank loan", limit: "Used from the cash credit limit", payables: "You owe suppliers", credit_cgst: "GST credit left: CGST", credit_sgst: "GST credit left: SGST", credit_igst: "GST credit left: IGST"};
  const reason = k => el("form", {class: "row", onsubmit: guarded(async ev => { await call(`ledger/v1/entries/${k}/withdraw`, {why: ev.target ? ev.target.querySelector("input").value : ""}); toast("Withdrawn"); main.querySelectorAll("input").forEach(x => { x.value = x.defaultValue; }); draw(); })}, el("input", {type: "text", required: true, minlength: 3, maxlength: 200, placeholder: "Reason", "aria-label": "Why is " + k + " withdrawn?"}), el("button", {class: "quiet"}, "Withdraw"));
  const opened = Object.keys(s.units).filter(u => s.opening[u]);
  return [unitPick(s), s.entries || !s.root || FRONT.demo === false ? "" : el("section", {class: "card"}, el("h2", {}, "Try it with sample figures"), el("p", {}, "Three months of an invented shop: opening balances, sales, expenses and a stock count. The bills come from the purchase books."), el("button", {class: "quiet", onclick: guarded(async () => { await call("ledger/v1/samples", {}); location.hash = "#/accounts/table"; })}, "Add the sample figures")),
    el("div", {class: "two"},
      el("form", {class: "card", onsubmit: save(() => ({kind: "sale", date: val("saleday"), rate: Number(val("salerate")), cash: n("salecash"), bank: n("salebank"), credit: n("salecredit"), party: val("saleparty"), gstin: val("salegstin").toUpperCase(), number: val("salenumber"), hsn: val("salehsn")}))}, el("h2", {}, "Sales"), el("p", {class: "muted"}, "One line for a day and GST rate. Write amounts as the customer paid them, GST included."),
        day("saleday"), pick("salerate", "GST rate", s.rates.map(x => [x, x + "%"])), num("salecash", "Paid in cash"), num("salebank", "Paid by UPI, card or bank"), num("salecredit", "Sold on credit"),
        el("details", {}, el("summary", {}, "Invoice to a customer with a GSTIN"), input("saleparty", "Customer", ""), input("salegstin", "GSTIN", "", {maxlength: 15}), input("salenumber", "Invoice number", ""), input("salehsn", "HSN", "", {maxlength: 8, inputmode: "numeric"})), el("button", {}, "Enter the sales")),
      el("div", {},
        el("form", {class: "card", onsubmit: save(() => ({kind: "expense", date: val("costday"), account: val("costwhat"), amount: n("costamount"), way: val("costway"), note: val("costnote")}))}, el("h2", {}, "Expense"), day("costday"), pick("costwhat", "What for", s.expenses.map(x => [x, x])), num("costamount", "Amount"), pick("costway", "Paid with", ways), input("costnote", "Note", ""), el("button", {}, "Enter the expense")),
        !s.units.goods ? "" : el("form", {class: "card", onsubmit: save(() => ({kind: "stock", unit: "goods", date: val("stockday"), amount: n("stockvalue")}))}, el("h2", {}, "Stock count"), el("p", {class: "muted"}, "Without a count the profit cannot be worked out."), day("stockday"), num("stockvalue", "Value of all goods, at cost without GST"), el("button", {}, "Enter the count"))),
      el("form", {class: "card", onsubmit: save(() => ({kind: val("movekind"), date: val("moveday"), amount: n("moveamount"), way: val("moveway"), party: val("moveparty"), note: val("movenote")}))}, el("h2", {}, "Other money"), pick("movekind", "What happened", Object.entries(s.moves)), day("moveday"), num("moveamount", "Amount"), pick("moveway", "Cash or bank", ways), input("moveparty", "Name", "", {}, "Of the customer or supplier, if there is one"), input("movenote", "Note", ""), el("button", {}, "Enter")),
      opened.length ? el("section", {class: "card"}, el("h2", {}, "Opening balances"), el("ul", {}, opened.map(u => el("li", {}, `${s.units[u]}: entered (${s.opening[u]})`)))) : "",
      opened.length === Object.keys(s.units).length ? "" : el("form", {class: "card", onsubmit: save(() => ({kind: "opening", date: val("openday"), opening: Object.fromEntries(Object.keys(names).map(k => [k, n("open_" + k)]).filter(([, x]) => x))}))}, el("h2", {}, "Opening balances"), el("p", {class: "muted"}, "What was there on the first day. Your own capital is worked out from it."), day("openday"), Object.entries(names).map(([k, t]) => num("open_" + k, t)), el("button", {}, "Enter the balances"))),
    el("section", {class: "card scroll"}, el("h2", {}, "Entries made by a person"), s.own.length ? el("table", {}, el("thead", {}, el("tr", {}, ["ID", "What", "Part", "Entered", "By", ""].map(x => el("th", {}, x)))), el("tbody", {}, s.own.map(x => el("tr", {}, el("td", {}, x.key), el("td", {}, x.kind), el("td", {}, s.units[x.unit]), el("td", {}, x.created.replace("T", " ")), el("td", {}, x.by || "This computer"), el("td", {}, x.gone ? `Withdrawn: ${x.why}` : reason(x.key)))))) : el("p", {class: "muted"}, "None yet."))];
}

function billsPage(s) {
  return [el("section", {class: "card scroll"}, el("h2", {}, "What a bill was for"), el("p", {class: "muted"}, "A bill counts as goods to sell until you say otherwise. For some purchases, such as food or a car, the law allows no GST credit (section 17(5))."),
    s.bills.length ? el("table", {}, el("thead", {}, el("tr", {}, ["Date", "ID", "Supplier", "Bill number", "Bought for"].map(x => el("th", {}, x)))), el("tbody", {}, s.bills.map(b => {
      const use = el("select", {"aria-label": "What was bill " + b.number + " for?", onchange: guarded(async () => { await call("ledger/v1/use", {bill: b.bill, use: use.value}); toast("Saved. The statements follow in a few seconds"); })}, Object.entries(s.uses).map(([k, t]) => el("option", {value: k, selected: k === b.use}, t)));
      return el("tr", {}, el("td", {}, date(b.date)), el("td", {}, b.txn ? el("a", {href: "#/tx/" + b.txn}, b.txn) : ""), el("td", {}, b.party), el("td", {}, b.number), el("td", {}, use));
    }))) : el("p", {}, "No bill is in the ", el("a", {href: "#/books"}, "purchase books"), " yet."))];
}

function letterPage(s) {
  const out = el("div", {role: "status"});
  return [el("section", {class: "card"}, el("h2", {}, "Letter to the bank"), el("p", {class: "muted"}, "Patram writes the sentences, without any number. The program puts the figures below them. Read it before you use it: nothing is sent."),
    el("button", {onclick: guarded(async () => { out.textContent = "Patram is writing"; try { const x = await call("ledger/v1/letter?period=" + PERIOD, {}); out.replaceChildren(el("p", {class: "lead"}, x.text), el("table", {}, el("tbody", {}, x.figures.map(([a, b]) => el("tr", {}, el("td", {}, a), el("td", {class: "num"}, b))))), el("p", {class: "muted"}, x.by === "patram" ? "Sentences by Patram, checked by the program. Figures by the program." : "Written by the program.")); } catch (e) { out.textContent = ""; throw e; } })}, "Write the letter"), out)];
}
