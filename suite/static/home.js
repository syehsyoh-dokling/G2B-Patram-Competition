"use strict";
// The papers that came in, one page per kind of work, and the measured results. The dashboard is in dashboard.js, the payments in paylist.js.

function truckPicture() {  // the drawing of the first page, standing still, with the name of the company over the gate
  const svg = drawing(GATE), sign = svg.querySelector(".sign"), name = (FRONT.company ? FRONT.company.name : "G2B").slice(0, 34);
  sign.textContent = name; sign.setAttribute("font-size", Math.min(46, Math.round(1000 / name.length)));
  svg.removeAttribute("role"); svg.removeAttribute("aria-label"); svg.setAttribute("aria-hidden", "true");
  return el("div", {class: "pic truck"}, svg);
}

const WORK = {  // one box on the dashboard and one page each
  trucks: {page: "gate", title: "Manual Gate Clearance", text: "For a truck whose tax invoice, e-way bill or lorry receipt never came by email, folder or phone. Choose the documents that the driver really carries, add a file for each, and submit. They join the other papers in the Document Inbox, and the same check follows: do the truck and its papers belong together?", empty: "No truck yet.", unit: ["truck", "trucks"],
    picture: truckPicture},
  invoices: {page: "check", title: "Invoice Verification", text: "Every value gets its own answer: accepted, to check, or not read. A wrong number is stopped, not guessed.", empty: "No invoice yet.", unit: ["invoice", "invoices"],
    picture: () => el("div", {class: "pic sums"}, [["Taxable value", "2,65,091.20", "ok"], ["IGST 18%", "47,716.42", "ok"], ["Invoice total", "3,12,807.62", "ok"]].map(([a, b, s]) => el("p", {}, el("span", {}, a), el("b", {}, b), el("i", {class: s}, "✓"))))},
  books: {page: "books", title: "Purchase Register", text: "Supplier bills become a purchase register with the GST credit, ready for your accountant and for Tally.", empty: "No bill yet.", unit: ["bill", "bills"],
    picture: () => el("div", {class: "pic register"}, el("table", {}, el("tbody", {}, [["SYN/26-27/2938", "2,65,091.20", "47,716.42"], ["SYN/26-27/2991", "1,00,494.00", "18,088.92"], ["", "3,65,585.20", "65,805.34"]].map(r => el("tr", {}, r.map(x => el("td", {}, x)))))))},
  library: {page: "library", title: "Ask Patram", text: "Ask contracts, memos, circulars and old papers in English or Hindi. Each answer names its page and folder, or says there is none.", empty: "No question yet.", unit: ["question", "questions"],
    picture: () => el("div", {class: "pic talk"}, el("q", {lang: "hi"}, "आय प्रमाण पत्र का शुल्क कितना है?"), el("q", {}, "What is the fee for an income certificate?"))},
};
const plural = (n, [one, many]) => `${n} ${n === 1 ? one : many}`;
const days = d => Math.round((new Date(d + "T00:00") - new Date(TODAY + "T00:00")) / 864e5);
const dueText = d => { const n = days(d); return n < 0 ? `${-n} day${n === -1 ? "" : "s"} late` : n === 0 ? "today" : n === 1 ? "tomorrow" : `in ${n} days`; };
const openPay = r => ["ready", "approved", "returned"].includes(r.state) && r.result && r.result.outcome !== "HOLD";

function counted(items) {  // papers that wait, beside the menu
  document.getElementById("count").textContent = items.filter(x => ["ready", "unclear"].includes(x.state)).length || "";
  sums();
}

// ---------- the waiting room: papers and trucks wait for each other ----------
const PAPERS_WAIT = {here: ["ok", "Its truck is here"], waiting: ["none", "Waits for its truck"], late: ["person", "Its truck has not come"], choose: ["person", "Choose the truck"], reading: ["running", "Patram reads the vehicle number"]};
const TRUCK_WAITS = {here: ["ok", "Its papers are here"], waiting: ["none", "Waits for its papers"], late: ["person", "No papers yet"], choose: ["person", "Choose the papers"]};
const NOROOM = {papers: [], trucks: [], start: false, wait: false};
const lasting = m => m < 90 ? plural(m, ["minute", "minutes"]) : m < 2880 ? plural(Math.round(m / 60), ["hour", "hours"]) : plural(Math.round(m / 1440), ["day", "days"]);
const paperLine = p => p.state === "reading" ? "" : [p.vehicles.length ? "Vehicle " + p.vehicles.join(" or ") : "The vehicle number was not read", p.until ? "e-way bill valid until " + date(p.until) : ""].filter(Boolean).join(", ");
const meet = (paper, truck) => guarded(async () => { location.hash = "#/tx/" + (await call("start/" + paper, {module: "trucks", sighting: truck})).txn_id; });

const later = () => { clearTimeout(timer); timer = setTimeout(() => typing() ? later() : draw(), 15000); };  // new mail shows up without a click

function payLink(r, list) {
  const t = list.find(x => x.links.some(l => home(l.module) === "payments" && l.record_id === r.id));
  return el("a", {href: t ? "#/tx/" + t.txn_id : "#/payments"}, el("strong", {}, `${r.bill.supplier_name || "Supplier"}, ${money(r.bill.grand_total)}`), el("small", {}, `${date(r.result.due)}, ${dueText(r.result.due)}`));
}

async function checkAll() {
  const src = (await call("inbox/v1/sources")).sources;
  const got = await Promise.all(src.map(s => call(`inbox/v1/sources/${s.id}/check`, {}).catch(e => ({ok: false, said: e.message, new: 0}))));
  const bad = got.find(x => !x.ok), n = got.reduce((a, x) => a + x.new, 0);
  toast(bad ? bad.said : n ? `${plural(n, ["letter", "letters"])} with papers came in` : "Nothing new");
  draw();
}

// ---------- papers in ----------
const STATE = {collecting: ["running", "Coming in"], sorting: ["running", "Patram is sorting"], ready: ["ok", "Ready to start"], starting: ["running", "Starting"], unclear: ["person", "Needs a person"], started: ["none", "Started"], aside: ["none", "Set aside"]};
const GOES = {trucks: "Gate Clearance", invoices: "Invoice Verification", books: "Purchase Register", orders: "POs & Contracts"};

async function pageInbox(turn) {
  const [items, src, rule, wait] = await Promise.all([call("inbox/v1/items"), call("inbox/v1/sources"), call("inbox/v1/rule"), call("waiting").catch(() => NOROOM)]);
  if (turn !== showing) return;
  counted(items);
  const names = {email: "Email", folder: "Folder", phone: "Phone", manual: "Handed in at the gate by"}, inside = ["folder", "phone", "manual"];
  const card = x => {
    const open = ["ready", "unclear"].includes(x.state), day = el("input", {type: "date", value: x.received.slice(0, 10) > TODAY ? TODAY : x.received.slice(0, 10), max: TODAY, "aria-label": "Day of arrival"});
    const begin = module => guarded(async () => { const r = await call("start/" + x.id, {module, arrived: day.value || null}); location.hash = r.order ? "#/po/" + r.order : "#/tx/" + r.txn_id; });
    const ahead = guarded(async () => { location.hash = "#/tx/" + (await call("start/" + x.id, {ahead: true})).txn_id; });
    const p = wait.papers.find(y => y.id === x.id), here = p ? p.trucks : [];
    const fits = [x.channel === "manual" ? ["Tax invoice", "E-way bill", "Lorry receipt"].every(k => x.kinds.includes(k)) && "trucks" : x.pages === 3 || x.pages === 4 ? "trucks" : null, ...(x.pages === 1 ? ["invoices", "books"] : []), "orders"].filter(Boolean);
    return el("li", {class: "letter" + (open ? "" : " old")},
      el("div", {class: "thumbs"}, Array.from({length: x.pages}, (_, k) => el("a", {href: `/api/inbox/v1/items/${x.id}/files/${k + 1}`, target: "_blank"}, el("img", {src: `/api/inbox/v1/items/${x.id}/files/${k + 1}`, alt: `Page ${k + 1}`, loading: "lazy"}), el("small", {}, x.kinds[k] || "")))),
      el("div", {}, el("h2", {}, x.subject || ({folder: "Papers in the folder", phone: "Papers from the phone", manual: "Papers from the driver"}[x.channel] || "No subject")), el("p", {class: "muted"}, (inside.includes(x.channel) ? `${names[x.channel]} ${x.name}, ` : `${names[x.channel]} from ${x.name ? x.name + ", " : ""}${x.sender}, `) + `${date(x.received)} ${x.received.slice(11, 16)}`),
        x.known ? "" : el("p", {class: "muted"}, "This sender is not on your list."),
        el("p", {}, badge(...(p ? PAPERS_WAIT[p.state] : STATE[x.state])), " ", x.module && open ? `For: ${GOES[x.module]}` : x.why || ""),
        open && x.channel === "manual" && /^Missing/.test(x.why || "") ? el("p", {class: "muted"}, "When the driver has it: hand in all the papers together under ", el("a", {href: "#/trucks"}, "Manual Gate Clearance"), ", then set this one aside.") : "",
        p ? el("p", {class: "muted"}, paperLine(p)) : "", p && p.near.length ? el("p", {class: "muted"}, "A truck with almost the same number is at the gate. Look at both.") : ""),
      el("div", {class: "do"}, x.txn ? el("a", {class: "button quiet", href: x.txn.startsWith("PO-") ? "#/po/" + x.txn.slice(3) : "#/tx/" + x.txn}, x.txn.startsWith("PO-") ? "Open the order" : "Open " + x.txn) : "",
        here.map(t => el("button", {onclick: meet(x.id, t.id)}, `Compare with the truck of ${date(t.at)} ${t.at.slice(11, 16)}`)),
        open && x.module === "trucks" && x.order.length === 3 ? el("button", {class: here.length ? "quiet" : "", onclick: ahead}, "Check before the drive") : "",
        open && x.module === "trucks" ? el("label", {}, "Day of arrival ", day) : "",
        open ? x.module ? el("button", {class: p ? "quiet" : "", onclick: begin(x.module)}, x.module === "orders" ? "Read this order" : p ? "Start without its picture" : "Start the check") : fits.map(m => el("button", {class: "quiet", onclick: begin(m)}, "Use for: " + GOES[m])) : "",
        open ? el("button", {class: "quiet", onclick: guarded(async () => { await call(`inbox/v1/items/${x.id}/aside`, {}); draw(); })}, "Set aside") : ""));
  };
  const said = s => el("li", {}, el("strong", {}, {email: s.address, folder: "Folder " + (s.name || ""), sample: "Sample mailbox"}[s.kind]), ` ${s.checked ? `${s.said || ""}, looked at ${s.checked.slice(11, 16)}` : "not looked at yet"}${s.minutes ? `, every ${s.minutes === 1 ? "minute" : s.minutes + " minutes"}` : ""}`);
  main.replaceChildren(el("div", {class: "head"}, el("div", {}, el("h1", {}, "Document Inbox"), el("p", {class: "muted"}, "Papers come by email, from a folder, from the G2B app on a phone, or by hand at the gate. Patram says what each page is; the program sorts them.")),
      el("div", {class: "row"}, el("button", {onclick: guarded(checkAll)}, "Check now"), tryTrip(), el("a", {class: "button quiet", href: "#/settings/sources"}, "Sources"))),
    src.sources.length ? el("ul", {class: "sources"}, src.sources.map(said)) : el("p", {class: "card"}, "No mailbox is connected. ", el("a", {href: "#/settings/mails"}, "Connect a mailbox")),
    rule.start ? el("p", {class: "muted"}, "Papers of senders on your list are started by themselves" + (rule.ahead ? "; papers of a truck are checked before it drives." : rule.wait ? "; papers for the gate as soon as their truck is there." : ".")) : "",
    items.length ? mailroom(items, card) : el("p", {class: "muted"}, "Nothing has come in yet."));
  const waits = new Set(wait.papers.filter(p => p.state !== "reading" && !(p.known && p.alone)).filter(() => !rule.ahead).map(p => p.id));
  if (items.some(x => ["collecting", "sorting", "starting"].includes(x.state)) || wait.papers.some(p => p.state === "reading") || items.some(x => x.state === "ready" && x.known && x.module === "orders") || rule.start && items.some(x => x.state === "ready" && x.known && !waits.has(x.id))) again(); else later();
}

// ---------- one page per kind of work ----------
async function pageWork(turn, m) {
  const w = WORK[m], list = await sync();
  if (turn !== showing) return;
  const mine = list.flatMap(t => t.links.filter(l => l.module === m).map(l => ({...l, title: t.title}))).sort((a, b) => b.record_id - a.record_id);
  const own = !mine.length ? null : m === "trucks" ? await gateLanes(mine) : m === "invoices" ? await invoiceStrips(mine) : null;
  if (turn !== showing) return;
  main.replaceChildren(el("h1", {}, w.title), el("p", {class: "lead"}, w.text), el("div", {class: "startwork"}, m === "trucks" ? manualForm() : starter(m, LINE.indexOf(m)), m === "invoices" ? specimen() : w.picture()), m === "trucks" ? starter(m, 0, true) : "",
    ...(own ? [own] : [el("h2", {}, mine.length ? plural(mine.length, w.unit) : ""), mine.length ? el("ul", {class: "jobs"}, mine.map(l => el("li", {}, el("a", {class: "job two", href: "#/tx/" + l.txn_id}, el("span", {class: "who"}, el("strong", {}, l.txn_id), el("small", {}, l.title || "")), el("span", {}, badge(l.status, l.summary || WORD[l.status])))))) : el("p", {class: "muted"}, w.empty)]));
  if (mine.some(l => l.status === "running")) again();
}
