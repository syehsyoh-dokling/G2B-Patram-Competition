"use strict";
// Settings: the company, where Patram runs, where papers come from, automatic payment, and the modules.

const TABS = {start: ["Setup Checklist", tabStart], anything: ["Upload Any Document", () => tabAnything()], company: ["Company Profile", tabCompany], keys: ["Connections & Keys", () => tabKeys()], model: ["AI Model", tabModel], mails: ["Email Integration", tabEmail], sources: ["Folders & Drives", tabDrives], camera: ["Camera Setup", tabCamera], documents: ["Document Upload", tabDocuments], people: ["Users & Roles", tabPeople], phones: ["Mobile Devices", tabPhones], payments: ["Payment Automation", tabPayments], modules: ["System Health", tabModules]};

async function pageSettings(turn, tab) {
  tab = TABS[tab] ? tab : "start";
  const body = await TABS[tab][1]();
  if (turn !== showing) return;
  main.replaceChildren(el("h1", {}, TABS[tab][0]), FRONT.who && FRONT.who.looks && !["anything", "start"].includes(tab) ? el("p", {class: "muted"}, "Open demo: every page can be looked at. Changes are refused here, because everybody shares this demo; on your own computer everything can be tried.") : "", el("div", {class: "setbody"}, ...[body].flat()));
}
const input = (id, label, value, more, hint) => el("div", {class: "in"}, el("label", {for: id}, label), el("input", {id, type: "text", value: value ?? "", autocomplete: "off", spellcheck: "false", ...more}), hint ? el("small", {}, hint) : "");
const val = id => document.getElementById(id).value.trim();

// ---------- the list for the first day: what is set up, and what is still missing ----------
async function tabStart() {
  const ask = p => call(p).catch(() => null);
  const [model, src, rule, out, to, cams, dirs, docs, people, phones, vendors, auto] = await Promise.all(["model", "inbox/v1/sources", "inbox/v1/rule", "passes/v1/account", "passes/v1/people", "camera/v1/cameras", "camera/v1/folders", "library/v1/documents", "people", "phones", "payments/v1/vendors", "payments/v1/auto"].map(ask));
  const kinds = k => ((src && src.sources) || []).filter(s => k.includes(s.kind)), count = (x, one, many) => x ? plural(x, [one, many]) : "", list = x => Array.isArray(x) ? x : (x && (x.cameras || x.folders)) || [];
  const seen = list(cams).length + list(dirs).length, papers = docs ? docs.documents.length + docs.folders.reduce((a, f) => a + f.count, 0) : 0, ready = vendors ? vendors.vendors.filter(v => v.account).length : 0;
  const steps = [
    ["Company", "company", FRONT.company && FRONT.company.gstin, "Name and GSTIN are saved", "Write name and GSTIN of your company"],
    ["Patram model", "model", model && model.mode !== "demo", model && PLACES[model.mode][0], "The demo is running: only the samples can be read"],
    ["Email that comes in", "mails", kinds(["email", "sample"]).length, count(kinds(["email", "sample"]).length, "mailbox", "mailboxes") + " connected", "Connect the mailbox that vendors write to"],
    ["Email that goes out", "mails", out && (out.address || out.demo) && to && to.people.length, `${out && out.address || "Demo outbox"}, ${count(to && to.people.length, "person gets", "people get")} the go-ahead`, "Give the account that sends, and the people who get the go-ahead"],
    ["Folders, Google Drive, network", "sources", kinds(["folder", "disk", "drive"]).length, count(kinds(["folder", "disk", "drive"]).length, "place", "places") + " connected", "Connect a folder of this computer, of your network, or Google Drive", true],
    ["Gate camera", "camera", seen, count(seen, "camera or folder", "cameras or folders") + " connected", "Connect the camera at the gate, or the folder it writes to", true],
    ["Documents", "documents", papers, count(papers, "document", "documents") + " in the archive", "Upload contracts, price memos and rules"],
    ["Users", "people", people && people.people.length > 1, people && count(people.people.length, "account", "accounts"), "Create a user for everybody who works with G2B", true],
    ["Vendors", "/vendors", ready, count(ready, "vendor", "vendors") + " with a confirmed bank account", "Add the companies you buy from, with their bank account"],
    ["Phones", "phones", phones && phones.phones.length, phones && count(phones.phones.length, "phone", "phones") + " joined", "Join the phones of drivers, gate and purchase desk", true],
    ["Start by itself", "mails", rule && rule.start, "Papers of known senders start without a click", "Papers wait until a person starts them", true],
    ["Automatic payment", "payments", auto && auto.on, auto && `On, up to ${money(auto.limit)} for a bill`, "Off: a person releases every payment", true]];
  const open = steps.filter(s => !s[2] && !s[5]).length;
  return el("div", {}, el("section", {class: "progress"}, el("b", {}, `${steps.filter(s => s[2]).length}/${steps.length}`), el("h2", {}, open ? `${plural(open, ["step is", "steps are"])} still open` : "G2B is ready"), el("ol", {"aria-hidden": "true"}, steps.map(s => el("li", {class: s[2] ? "ok" : s[5] ? "" : "person"})))), el("section", {class: "card"}, el("ol", {class: "steps setup"}, steps.map(([name, to_, ok, done, todo, free]) => el("li", {}, el("div", {class: "source"},
    el("div", {}, el("a", {href: to_[0] === "/" ? "#" + to_ : "#/settings/" + to_}, el("strong", {}, name)), el("small", {}, ok ? done : todo)), badge(ok ? "ok" : free ? "none" : "person", ok ? "Done" : free ? "If you need it" : "To do")))))));
}
async function tabDocuments() {
  const [x, p] = await Promise.all([call("library/v1/documents"), call("programs")]);
  return [el("p", {}, "Contracts, price memos, circulars and rules. Patram reads every page once; then they can be found, asked, and compared with invoices. Papers of one vendor are better added on the page of this ", el("a", {href: "#/vendors"}, "vendor"), "."), addDocuments(x, p, "")];
}

// ---------- where Patram runs ----------
const PLACES = {
  own: ["On your own server", "Patram 1.5 has open weights (Apache 2.0). It runs on a GPU in your office or your cloud; papers stay with you.", "Pictures go only to the address below."],
  hosted: ["Hosted API of BharatGen", "No GPU needed. Every page is sent to BharatGen over the internet and may be used to train the model.", "Use test papers only."],
  demo: ["Saved answers (demo)", "Answers Patram gave earlier for the sample papers. Everything after the answers is the real program.", "Nothing leaves this computer."],
};
async function tabModel() {
  const x = await call("model"), say = el("p", {role: "status"});
  let mode = x.mode;
  const more = el("div", {}), choice = () => ({mode, server: mode === "own" ? val("server") : x.server, per_minute: mode === "hosted" ? Number(val("pace")) : x.per_minute, key: mode === "demo" ? "" : val("key")});
  const details = () => more.replaceChildren(...(mode === "own" ? [input("server", "Address of the server", x.server, {}, "Any server with the OpenAI format, for example vLLM"), input("key", "Key, if the server needs one", "", {type: "password", autocomplete: "new-password", placeholder: x.own_end || "None"}),
        el("details", {}, el("summary", {}, "Start Patram on a GPU with vLLM"), el("pre", {}, "vllm serve bharatgenai/Patram1.5-7B --dtype half --tensor-parallel-size 2"))]
      : mode === "hosted" ? [el("p", {class: "muted"}, x.hosted), input("key", "Key", "", {type: "password", autocomplete: "new-password", placeholder: x.hosted_end || "Paste your key"}, x.hosted_end ? "Empty: the saved key stays" : "Only its last four characters are shown again"), input("pace", "Calls per minute at most", x.per_minute, {type: "number", min: 1, max: 600})] : []));
  const pick = ([k, [name, text, note]]) => el("label", {class: "place"}, el("input", {type: "radio", name: "place", value: k, checked: k === mode, onchange: () => { mode = k; say.textContent = ""; details(); }}), el("strong", {}, name, " ", k === x.mode ? badge("ok", "In use") : ""), pathOf(k), el("span", {}, text), el("small", {}, note));
  details();
  return [el("section", {class: "card"}, el("h2", {}, "Where does Patram 1.5 run?"), el("div", {class: "places"}, Object.entries(PLACES).map(pick)), more, say,
      x.can_change ? el("div", {class: "row"}, el("button", {class: "quiet", onclick: guarded(async () => { say.textContent = "Asking the server"; try { say.textContent = (await call("model/test", choice())).said; } catch (e) { say.textContent = ""; throw e; } })}, "Test the connection"),
        el("button", {onclick: guarded(async () => {
          const want = choice(), t = await call("model/test", want);
          if (!t.ok) { say.textContent = t.said + " Nothing was changed."; return; }
          await call("model", want);
          say.textContent = "The modules start again with this choice. This takes some seconds.";
          for (let k = 0; k < 60; k++) {
            await new Promise(r => setTimeout(r, 1000));
            const [now, h] = [await call("model").catch(() => ({})), await call("health").catch(() => ({modules: {}}))];
            if (k > 2 && now.running === want.mode && Object.values(h.modules).every(m => m.ok)) { await mode_(); toast("Patram now runs here: " + PLACES[want.mode][0]); draw(); return; }
          }
          throw new Error("The modules did not come back in time. Look at the window where the application was started");
        })}, "Use this")) : el("p", {class: "muted"}, "In this installation the place is set by the start command.")),
    el("section", {class: "card"}, el("h2", {}, "Since the last start"), el("p", {}, `${x.asked} question${x.asked === 1 ? "" : "s"} answered by the model, ${x.from_saved} from answers saved before. The same page and question never cost a second call.`))];
}
const mode_ = () => mode();

// ---------- where papers come from ----------
async function tabEmail() {
  return [el("div", {class: "mailflow", "aria-hidden": "true"}, el("span", {}, "Vendors write to your mailbox"), el("b", {}, "G2B"), el("span", {}, "Owner, driver and gate get the go-ahead")),
    el("div", {class: "inout"}, el("div", {}, el("h2", {}, "Email that comes in"), ...await tabSources(true)), el("div", {}, el("h2", {}, "Email that goes out"), ...await tabMails()))];
}
function tabDrives() { return tabSources(false); }
async function tabSources(post) {  // post: mailboxes and messages, else folders and drives
  const [{sources, providers}, rule] = await Promise.all([call("inbox/v1/sources"), call("inbox/v1/rule")]);
  const act = (path, body, text) => guarded(async () => { const r = await call(path, body ? body() : {}); toast(text || r.said); draw(); }), mine = sources.filter(s => ["email", "sample"].includes(s.kind) === post);
  const every = s => { const pick = el("select", {"aria-label": "How often", onchange: () => act(`inbox/v1/sources/${s.id}/every`, () => ({minutes: Number(pick.value)}), "Saved")()}, [[0, "Only when I ask"], [1, "Every minute"], [5, "Every 5 minutes"], [15, "Every 15 minutes"], [60, "Every hour"]].map(([v, t]) => el("option", {value: v, selected: v === s.minutes}, t))); return pick; };
  const card = s => el("li", {class: "source"}, el("div", {}, el("strong", {}, {email: s.address, folder: s.address, disk: s.address, drive: s.address, sample: "Sample mailbox"}[s.kind]),
      el("small", {}, {email: providers[s.provider] && providers[s.provider].label, folder: "Folder: one folder inside for each truck; loose files belong together", disk: "Folder that is only searched, from the Document Library", drive: "Only searched, from the Document Library. G2B can read, nothing else", sample: "Four invented emails"}[s.kind]), el("small", {}, s.checked ? `${s.said}, ${s.checked.replace("T", " ")}` : "Not looked at yet")),
    s.kind === "email" ? changeMailbox(s) : "", el("div", {class: "row"}, [["drive", "disk"].includes(s.kind) ? "" : every(s), el("button", {class: "quiet", onclick: act(`inbox/v1/sources/${s.id}/check`)}, "Check now")], el("button", {class: "quiet", onclick: act(`inbox/v1/sources/${s.id}/remove`, null, "Removed. Papers that came in stay.")}, "Remove")));

  const provider = el("select", {id: "provider", onchange: () => hint()}, Object.entries(providers).map(([k, p]) => el("option", {value: k}, p.label))), help = el("small", {}), host = input("host", "Address of the mail server", "", {placeholder: "imap.example.in"});
  const secret = input("mailpass", "App password", "", {type: "password", autocomplete: "new-password"}, "Kept on this computer, never shown again");
  const app = el("div", {}, input("clientid", "Client ID of your Microsoft app", ""), input("clientsecret", "Client secret", "", {type: "password", autocomplete: "new-password"}));
  const hint = () => { help.textContent = providers[provider.value].help; host.hidden = provider.value !== "other"; app.hidden = provider.value !== "outlook"; secret.querySelector("label").textContent = app.hidden ? "App password" : "Refresh token"; };
  hint();
  const mail = el("form", {class: "card", onsubmit: act("inbox/v1/sources", () => ({kind: "email", provider: provider.value, host: val("host"), address: val("mailbox"), secret: val("mailpass"), client_id: app.hidden ? "" : val("clientid"), client_secret: app.hidden ? "" : val("clientsecret"), days: Number(val("days")), folder: val("folder"), minutes: 5}), "The mailbox is connected")},
    el("h2", {}, "Connect a mailbox"), el("p", {class: "muted"}, "The mailbox is opened to read only: nothing is marked, moved or deleted. Only pictures and PDFs are taken."), el("div", {class: "in"}, el("label", {for: "provider"}, "Mail service"), provider, help), host,
    input("mailbox", "Email address", "", {type: "email", placeholder: "purchases@company.in"}), secret, app, input("folder", "Folder", "INBOX"), input("days", "Look back, in days", 7, {type: "number", min: 1, max: 365}), el("button", {}, "Connect"));
  const start = el("input", {type: "checkbox", id: "start", checked: rule.start}), names = el("textarea", {id: "known", rows: 4, "aria-describedby": "knownhint"}, rule.known.join("\n"));
  const wait = el("input", {type: "checkbox", id: "wait", checked: rule.wait}), ahead = el("input", {type: "checkbox", id: "ahead", checked: rule.ahead}), bills = el("input", {type: "checkbox", id: "bills", checked: rule.bills === "books"});
  const connected = el("section", {class: "card"}, el("h2", {}, "Papers come from"), mine.length ? el("ul", {class: "plain"}, mine.map(card)) : el("p", {class: "muted"}, "Nothing is connected yet."),
      !post || sources.some(s => s.kind === "sample") ? "" : el("button", {class: "quiet", onclick: act("inbox/v1/sources", () => ({kind: "sample"}), "The sample mailbox is added")}, "Add the sample mailbox"));
  if (!post) return [connected, folderForm("inpath", "Connect a folder", "Papers that a phone, a scanner or a colleague puts there. Make one folder inside for each truck.", "inbox/v1/sources"),
    el("h2", {}, "Places to search"), el("p", {class: "muted"}, "The Document Library can also search every mailbox and folder above. Here you connect places that are only searched: their papers start nothing."), el("div", {class: "two"}, driveForm(), diskForm())];
  return [connected, mail,
    el("form", {class: "card", onsubmit: act("inbox/v1/rule", () => ({start: start.checked, known: names.value.split("\n"), wait: wait.checked, ahead: ahead.checked, bills: bills.checked ? "books" : "invoices", minutes: Number(val("roomminutes")), days: Number(val("roomdays"))}), "Saved")}, el("h2", {}, "Start by itself"),
      el("label", {class: "tick"}, start, el("span", {}, "Start the check as soon as papers of a sender on this list arrive")), el("div", {class: "in"}, el("label", {for: "known"}, "Senders you know, one per line"), names, el("small", {id: "knownhint"}, "An email address, or a whole domain such as @supplier.in. An address can be faked, so every check still runs in full.")),
      el("label", {class: "tick"}, ahead, el("span", {}, "Check the papers of a truck before it drives, and mail the go-ahead. The gate compares the truck when it comes")),
      el("label", {class: "tick"}, bills, el("span", {}, "For a small shop: a single bill goes straight into the purchase books, without the invoice check")),
      el("h2", {}, "Waiting room"), el("label", {class: "tick"}, wait, el("span", {}, "Otherwise: papers for the gate wait until the gate camera has seen their truck")), el("p", {class: "muted"}, "They are joined by the vehicle number. Without a gate camera switch this off: then the day of the letter counts as the day of arrival."),
      input("roomminutes", "A truck is late with its papers after this many minutes", rule.minutes, {type: "number", min: 1, max: 1440}), input("roomdays", "Papers wait for their truck for this many days", rule.days, {type: "number", min: 1, max: 30}, "Only if the e-way bill names no last day"), el("button", {}, "Save"))];
}

function driveForm() {
  const back = location.origin + "/hooks/google";
  return el("form", {class: "card", onsubmit: guarded(async () => { location.href = (await call("inbox/v1/google", {client_id: val("gid"), client_secret: val("gsecret"), folder: val("gfolder"), back: location.origin})).url; })},
    el("h2", {}, "Google Drive"), el("p", {class: "muted"}, "G2B asks Google for the right to read. It cannot change or delete anything."),
    el("details", {}, el("summary", {}, "What you need, once"), el("ol", {}, el("li", {}, "In the Google Cloud console make a project and switch on the Google Drive API."), el("li", {}, "Make an OAuth client of the type “Web application”, with this redirect address: ", el("code", {}, back)),
      el("li", {}, "While the project is in testing, add your account as a test user. Google then ends the sign-in after seven days."))),
    input("gid", "Client ID", "", {required: true, minlength: 10, maxlength: 200}), input("gsecret", "Client secret", "", {type: "password", autocomplete: "new-password", required: true}, "Kept on this computer, never shown again"),
    input("gfolder", "Link of a folder", "", {maxlength: 300, placeholder: "https://drive.google.com/drive/folders/..."}, "Empty: everything this account can see"), el("button", {}, "Sign in with Google"));
}
function diskForm() {
  return el("form", {class: "card", onsubmit: guarded(async () => { await call("inbox/v1/sources", {kind: "disk", address: val("diskpath"), minutes: 60}); toast("Connected. Its names are being read"); draw(); })},
    el("h2", {}, "Office folder"), el("p", {class: "muted"}, "A drive of this computer, a folder on the office server, or the folder of Google Drive for desktop. Names, folders and the text inside PDFs can be searched. A scan is found by its name."),
    input("diskpath", "Path of the folder", "", {required: true, maxlength: 200, placeholder: "\\\\server\\purchasing  or  G:\\My Drive\\Purchasing"}, "Files are only read"), el("button", {}, "Connect"));
}

// ---------- the rest ----------
async function tabPayments() {
  const rule = await call("payments/v1/auto").catch(() => null);
  return rule ? autoCard(rule) : el("p", {}, "The payments module is not running.");
}

async function tabCompany() {
  const c = FRONT.company || {};
  return [letterhead(c), el("form", {class: "card", oninput: liveLetterhead(), onsubmit: guarded(async () => { FRONT.company = await call("company", {name: val("c_name"), about: val("c_about"), city: val("c_city"), gstin: val("c_gstin").toUpperCase(), contact: val("c_contact")}); document.querySelector("#who strong").textContent = FRONT.company.name; toast("Saved"); })},
      el("h2", {}, "Company"), el("p", {class: "muted"}, "Shown on the first page, before the login."), input("c_name", "Name", c.name, {required: true, maxlength: 80}), input("c_about", "What the company does", c.about, {maxlength: 160}), input("c_city", "Place", c.city, {maxlength: 80}),
      input("c_gstin", "GSTIN", c.gstin, {maxlength: 15}), input("c_contact", "Contact or opening hours", c.contact, {maxlength: 120}), el("button", {}, "Save")),
    !FRONT.who.email || FRONT.who.email === "demo" ? el("p", {class: "muted"}, "The demo account has no password.") : el("form", {class: "card", onsubmit: guarded(async () => { await call("password", {old: val("p_old"), new: document.getElementById("p_new").value}); toast("Changed. Log in with the new password."); await open(); })},
      el("h2", {}, "Password"), el("p", {class: "muted"}, `Account ${FRONT.who.email}`), input("p_old", "Old password", "", {type: "password", autocomplete: "current-password", required: true}), input("p_new", "New password, at least 10 characters", "", {type: "password", autocomplete: "new-password", required: true, minlength: 10}), el("button", {}, "Change it"))];
}

async function tabModules() {
  const h = await call("health"), api = {trucks: "/api/trucks/v1/records", invoices: "/api/invoices/v1/records", library: "/api/library/v1/records", books: "/books/api/bills", payments: "/api/payments/v1/records", inbox: "/api/inbox/v1/items", passes: "/api/passes/v1/passes", camera: "/api/camera/v1/sightings", ledger: "/api/ledger/v1/state", freight: "/api/freight/v1/trips", billing: "/api/billing/v1/state", bank: "internal", transactions: "/api/transactions/v1/transactions", patram: "internal"};
  const name = {trucks: "Gate Clearance", invoices: "Invoice Verification", library: "Live Archive", books: "Purchase Register", payments: "Supplier Payments", inbox: "Document Inbox", passes: "Dispatch Approval", camera: "Gate Camera", ledger: "General Ledger", freight: "Freight & Rates", billing: "Customer Billing", bank: "Sandbox bank", transactions: "Transactions", patram: "Way to Patram"};
  const engine = {trucks: "Rules of the workflow, Z3 for the repair", invoices: "GST and arithmetic rules", library: "Search in the pages, DuckDB for tables", books: "GST rules, DuckDB for questions", payments: "Rules for the account, double payment and the last day to pay", inbox: "Reads mailboxes and folders, sorts by what Patram says each page is", passes: "Rules for who is told what and when; checks every number in the mail", camera: "OpenCV: notices what drives in and takes the picture",
    ledger: "One journal: debit equals credit, 14 reports", freight: "Agreed prices, the amount for a trip or a tonne", billing: "Price list, amount, GST and number of each bill",
    bank: "Stands in for a bank: transfers in a sandbox, no real money", transactions: "Joins the modules by ID", patram: "The only way to Patram 1.5: key, call limit, saved answers"};
  return [el("p", {class: "lead"}, "Each module is its own process with its own API and data. They do not call each other; this page joins them under one ID. In every module Patram reads and an engine works it out. Then Patram words the answer, or the program does; the page says which."),
    ...[...LAYERS, ["Others", Object.keys(h.modules).filter(m => !LAYERS.some(l => l[1].includes(m)))]].map(([title, keys]) => [title, keys.filter(m => h.modules[m])]).filter(([, keys]) => keys.length).map(([title, keys]) => el("section", {class: "layer"}, el("h2", {}, title), el("ul", {}, keys.map(m => el("li", {class: h.modules[m].ok ? "" : "failed"}, el("strong", {}, name[m] || m, badge(h.modules[m].ok ? "ok" : "failed", h.modules[m].ok ? "Running" : "Not running")), el("small", {}, engine[m] || ""), el("code", {}, api[m] || ""))))))];
}
