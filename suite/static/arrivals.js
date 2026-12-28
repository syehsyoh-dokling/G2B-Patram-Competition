"use strict";
// The go-ahead mails, the log of the gate, and the settings for both: people, mail account, folders and phones.

const MAIL = {queued: ["running", "Being sent"], sending: ["running", "Being sent"], sent: ["ok", "Sent"], kept: ["none", "In the outbox"], failed: ["failed", "Not sent"], stopped: ["none", "Stopped"]};
const CAME = {go: "ok", hold: "stop", person: "person", running: "running", choose: "person", unread: "person", nopapers: "person", aside: "none"};
const clockText = {file: "Time of the file: the picture itself does not say when it was taken", name: "Time from the file name", camera: "Time written by the camera"};
const table = (head, body) => el("div", {class: "scroll"}, el("table", {class: "log"}, el("thead", {}, el("tr", {}, head.map(x => el("th", {scope: "col"}, x)))), el("tbody", {}, body)));
const tripLink = t => el("a", {href: "#/tx/" + t}, t);

// ---------- go-ahead ----------
async function pagePasses(turn) {
  const [list, account] = await Promise.all([call("passes/v1/passes"), call("passes/v1/account")]);
  if (turn !== showing) return;
  const state = p => p.arrived ? badge("none", "Arrived") : p.outcome === "HOLD" ? badge("stop", "Hold: no go-ahead") : p.outcome === "PERSON" ? badge("person", "A person must look") : p.mails.length || p.said ? badge("ok", "Go-ahead given") : badge("running", "Patram writes the mail");
  const card = p => ticket(p, state, p.outcome === "GO" && !p.arrived && p.told ? el("button", {class: "quiet", onclick: guarded(async () => { await call(`passes/v1/passes/${p.txn}/send`, {}); toast("The mails are on their way"); draw(); })}, "Send it to everybody again") : "");
  main.replaceChildren(el("div", {class: "head"}, el("div", {}, el("h1", {}, "Dispatch Approval"), el("p", {class: "muted"}, "The papers of a truck agree: the owner, the driver, the gate and your purchase desk get a mail. Every trip keeps one ID until its payment.")),
      el("a", {class: "button quiet", href: "#/settings/mails"}, "People and mail account")),
    account.demo ? el("p", {class: "card"}, "Demo: mails stay in the outbox here, nothing is sent.") : !account.address ? el("p", {class: "card"}, "No mail account is connected, so mails stay in the outbox. ", el("a", {href: "#/settings/mails"}, "Connect one")) : "",
    list.length ? el("ul", {class: "passes"}, list.map(card)) : el("p", {class: "muted"}, "No trip yet. Take papers up in the Document Inbox with “Check before the drive”."));
  if (list.some(p => p.mails.some(m => ["queued", "sending"].includes(m.state)) || p.outcome === "GO" && !p.arrived && !p.told)) again(); else later();
}

// The sample trip: papers as a phone sends them, then two pictures of the gate.
const sampleFiles = async (module, path, more) => {
  const f = new FormData();
  for (const s of samples.filter(x => x.module === module)) f.append("files", await (await fetch("/api/samples/" + s.file)).blob(), s.file);
  for (const [k, v] of Object.entries(more)) f.append(k, v);
  await call(path, f);
};
const tryTrip = () => samples.some(s => s.module === "trip") && FRONT.demo ? el("button", {class: "quiet", onclick: guarded(async () => { await sampleFiles("trip", "inbox/v1/phone", {who: "Gate 1", note: "MH 19 CB 4071"}); toast("The papers came in"); location.hash = "#/inbox"; draw(); })}, "Use the sample papers of a phone") : "";
const tryGate = () => samples.some(s => s.module === "gate") && FRONT.demo ? el("button", {class: "quiet", onclick: guarded(async () => { await sampleFiles("gate", "camera/v1/photos", {source: "Phone Gate 1"}); toast("Two pictures came in"); draw(); })}, "Use the sample pictures") : "";

// ---------- the log of the gate ----------
const SPAN = {since: "", until: ""};
let REPORT = null;
async function pageArrivals(turn) {
  await sync();  // so the result of the gate stands beside the trip and in its diary
  const q = `?since=${SPAN.since}&until=${SPAN.until}`, x = await call("arrivals" + q);
  if (turn !== showing) return;
  const n = s => x.rows.filter(r => s.includes(r.state)).length;
  const tile = (k, text) => el("span", {}, el("b", {}, String(k)), text);
  const pick = (id, label) => { const i = el("input", {type: "date", id, value: x[id], onchange: () => { if (i.value) { SPAN[id] = i.value; REPORT = null; i.defaultValue = i.value; draw(); } }}); return el("label", {class: "row"}, label, i); };
  const join_ = (r, t) => el("button", {class: "quiet", onclick: guarded(async () => { await call("arrive", {txn: t, sighting: r.id}); draw(); })}, "Belongs to " + t);
  const why = r => r.state === "nopapers" && r.near.length ? "Almost the same number as on the papers below. Look at both."
    : {unread: "Look at the picture and compare it with the papers.", choose: "More than one set of papers fits.", nopapers: "No go-ahead was given for this number."}[r.state] || (r.why.length ? r.why.join("; ") : "");
  const row = r => el("tr", {}, el("td", {}, el("a", {href: `/api/camera/v1/sightings/${r.id}/camera.jpg`, target: "_blank"}, el("img", {src: `/api/camera/v1/sightings/${r.id}/camera.jpg`, alt: "Picture of this truck", loading: "lazy"}))),
    el("td", {}, el("span", {class: "clock"}, r.at.slice(11, 16)), el("br", {}), el("strong", {}, date(r.at)), r.clock === "file" ? el("small", {title: clockText.file}, " (time of the file)") : ""),
    el("td", {}, r.plate && r.sure ? el("b", {class: "plate"}, r.plate) : r.plate ? `${r.plate}?` : "–"), el("td", {}, r.source),
    el("td", {}, badge(CAME[r.state], r.result), why(r) ? el("small", {}, why(r)) : "", r.state === "choose" ? r.could.map(t => join_(r, t)) : r.near.map(t => join_(r, t)), r.state === "unread" ? x.waiting.map(w => join_(r, w.txn_id)) : ""),
    el("td", {}, r.invoice || "–"), el("td", {}, r.trips.length ? r.trips.map(t => { const at = where(t.links); return el("div", {}, tripLink(t.txn_id), at ? el("small", {}, `${MODULES[LINE[at.at]].name}: ${at.link.summary || WORD[at.link.status]}`) : ""); }) : "–"));
  main.replaceChildren(el("div", {class: "head"}, el("div", {}, el("h1", {}, "Arrival Log"), el("p", {class: "muted"}, "Every truck that a camera or a phone photographed: Patram reads its number on the picture, the program finds its papers and compares them.")),
      el("div", {class: "row noprint"}, el("a", {class: "button quiet", href: "/api/arrivals.csv" + q, download: true}, "Table for Excel"), el("button", {class: "quiet", onclick: () => window.print()}, "Print"),
        el("button", {onclick: guarded(async () => { REPORT = await call("arrivals/report" + q, {}); draw(); })}, "Write the report"))),
    el("div", {class: "row noprint span"}, pick("since", "From"), pick("until", "to")),
    REPORT ? el("section", {class: "card"}, el("h2", {}, `Report, ${date(x.since)}${x.since === x.until ? "" : " to " + date(x.until)}`), el("p", {class: "answer"}, REPORT.text), by(REPORT.by)) : "",
    el("section", {class: "station"}, el("p", {class: "counts"}, tile(x.rows.length, "trucks came"), tile(n(["go"]), "in order"), tile(n(["hold"]), "stopped"), tile(n(["person", "choose", "unread", "nopapers"]), "need a person")),
    x.rows.length ? table(["Picture", "Arrived", "Number plate", "Seen by", "Result", "Tax invoice", "Trip"], x.rows.map(row)) : el("p", {}, "No truck in these days. ", el("a", {href: "#/camera"}, "Add a picture or a recording")),
    el("h2", {}, "Still expected"), x.waiting.length ? table(["Trip", "Vehicle", "Tax invoice", "E-way bill valid until", "Papers"], x.waiting.map(w => el("tr", {}, el("td", {}, tripLink(w.txn_id)), el("td", {}, el("b", {class: "plate"}, w.vehicles.join(" or ") || "–")), el("td", {}, w.invoice || "–"), el("td", {}, w.until ? date(w.until) : "–"),
      el("td", {}, badge({GO: "ok", HOLD: "stop", PERSON: "person"}[w.outcome], {GO: "Go-ahead", HOLD: "On hold", PERSON: "Needs a person"}[w.outcome]))))) : el("p", {}, "No truck is on its way.")));
  if (x.rows.some(r => r.state === "running")) again(); else later();
}

const diary = list => list.length ? el("section", {class: "card"}, el("h2", {}, "What happened on this trip"), el("ol", {class: "diary"}, list.map(e => el("li", {}, el("time", {datetime: e.at}, `${date(e.at)}, ${e.at.slice(11, 16)}`), el("span", {}, e.text))))) : "";

// ---------- settings: people and mail account ----------
function editPerson(p, roles) {  // in place of the entry
  const at = [...document.querySelectorAll("button")].find(b => b.getAttribute("aria-label") === `Change ${p.name}`).closest("li"), role = el("select", {id: "e_role"}, Object.entries(roles).map(([k, t]) => el("option", {value: k, selected: k === p.role}, t)));
  at.replaceChildren(el("form", {class: "edit", onsubmit: guarded(async () => { await call("passes/v1/people/" + p.id, {role: role.value, name: val("e_name"), email: val("e_email"), vehicle: val("e_vehicle")}); toast("Saved"); draw(); })},
    el("div", {class: "in"}, el("label", {for: "e_role"}, "Role"), role), input("e_name", "Name", p.name, {required: true, maxlength: 80}), input("e_email", "Email address", p.email, {type: "email", required: true}),
    input("e_vehicle", "Only for this truck", p.vehicle, {maxlength: 20}), el("div", {class: "row"}, el("button", {}, "Save"), el("button", {type: "button", class: "quiet", onclick: () => draw()}, "Cancel"))));
}

async function tabMails() {
  const [{people, roles}, a] = await Promise.all([call("passes/v1/people"), call("passes/v1/account")]);
  const role = el("select", {id: "p_role"}, Object.entries(roles).map(([k, t]) => el("option", {value: k}, t)));
  const provider = el("select", {id: "m_provider", onchange: () => hint()}, Object.entries(a.providers).map(([k, p]) => el("option", {value: k, selected: k === a.provider}, p.label))), help = el("small", {});
  const server = el("div", {}, input("m_host", "Address of the mail server", a.host, {placeholder: "smtp.example.in"}), input("m_port", "Port", a.port, {type: "number", min: 1, max: 65535}), input("m_user", "User name at the server", a.user, {maxlength: 200, autocomplete: "off"}, "Empty: the email address"));
  const hint = () => { help.textContent = a.providers[provider.value].help; server.hidden = Boolean(a.providers[provider.value].host); };
  const on = el("input", {type: "checkbox", checked: a.on});
  hint();
  return [el("section", {class: "card"}, el("h2", {}, "Who gets the go-ahead"), el("p", {class: "muted"}, "Each person gets a mail of their own; nobody sees the other addresses."),
      people.length ? el("ul", {class: "plain"}, people.map(p => el("li", {class: "source"}, el("div", {}, el("strong", {}, p.name), el("small", {}, `${roles[p.role]}, ${p.email}`), el("small", {}, p.vehicle ? "Only for the truck " + p.vehicle : "For every truck")),
        el("div", {class: "row"}, el("button", {class: "quiet", "aria-label": `Change ${p.name}`, onclick: () => editPerson(p, roles)}, "Change"), el("button", {class: "quiet", onclick: guarded(async () => { await call(`passes/v1/people/${p.id}/remove`, {}); draw(); })}, "Remove"))))) : el("p", {}, "Nobody yet, so no mail is made.")),
    el("div", {class: "two"},
      el("form", {class: "card", onsubmit: guarded(async () => { await call("passes/v1/people", {role: role.value, name: val("p_name"), email: val("p_email"), vehicle: val("p_vehicle")}); toast("Added"); draw(); })}, el("h2", {}, "Add a person"),
        el("div", {class: "in"}, el("label", {for: "p_role"}, "Role"), role), input("p_name", "Name", "", {required: true, maxlength: 80}), input("p_email", "Email address", "", {type: "email", required: true}),
        input("p_vehicle", "Only for this truck", "", {placeholder: "MH 19 DA 2278", maxlength: 20}, "Empty: for every truck. Useful for an owner or a driver"), el("button", {}, "Add")),
      el("form", {class: "card", onsubmit: guarded(async () => { await call("passes/v1/account", {on: on.checked, provider: provider.value, host: val("m_host"), port: Number(val("m_port")), address: val("m_address"), user: server.hidden ? "" : val("m_user"), name: val("m_name"), secret: val("m_secret")}); toast("Saved"); draw(); })},
        el("h2", {}, "Mail account that sends"), a.demo ? el("p", {class: "muted"}, "In the demo nothing is sent, whatever stands here.") : el("p", {class: "muted"}, "Saving tests the login. It sends no mail."), el("label", {class: "tick"}, on, el("span", {}, "Send the go-ahead by itself as soon as the papers of a truck agree")),
        el("div", {class: "in"}, el("label", {for: "m_provider"}, "Mail service"), provider, help), server, input("m_address", "Email address", a.address, {type: "email", placeholder: "purchase@company.in"}, "Empty: mails stay in the outbox"), input("m_name", "Name of the sender", a.name, {maxlength: 80}),
        input("m_secret", "App password", "", {type: "password", autocomplete: "new-password", placeholder: a.secret_end || ""}, a.secret_end ? "Empty: the saved password stays" : "Kept on this computer; only shown as dots"), el("button", {}, "Save")))];
}

// ---------- settings: phones ----------
const SIDES = {transport: ["Driver, truck owner or manager", "sends the three papers of a truck and pictures of trucks at the gate, and asks what was decided about one truck by its whole number."], staff: ["Gate guard or purchase desk", "sees what was decided about every truck, and sends papers and pictures too."], shop: ["Business owner", "photographs bills for the purchase books, enters sales and expenses, and sees a short summary of the shop."]};
async function tabPhones() {
  const [x, a] = await Promise.all([call("phones"), appFacts()]), code = el("p", {class: "code", role: "status"});
  const make = role => el("button", {type: "button", class: "quiet", onclick: guarded(async () => { const c = await call("phones/code", {role}); code.textContent = `${c.code}  (${SIDES[c.role][0]})`; })}, SIDES[role][0]);
  return [el("aside", {class: "handset"}, el("div", {}, el("strong", {}, "G2B"), el("p", {}, "Write the address and the code here, once."), code, el("p", {class: "muted"}, "The code shows on this phone after you choose who will use it."))), el("section", {class: "card"}, el("h2", {}, "Join a phone"), el("ol", {class: "steps"},
      el("li", {}, "Whoever runs G2B opens it for phones: its start gets the word ", el("code", {}, "--phone"), ". ", x.addresses.length ? badge("ok", "Done") : badge("person", "Not yet: no phone can reach this computer")),
      el("li", {}, "Open this address on the phone, in the same Wi-Fi: ", x.addresses.length ? x.addresses.map((a, k) => [k ? " or " : "", el("code", {}, a)]) : el("code", {}, "shown here after the start")),
      el("li", {}, x.app ? ["Install the ", el("a", {href: appLink(a.version), download: a.version ? `g2b-${a.version}.apk` : "g2b.apk"}, "G2B app for Android"), a.version ? ` (version ${a.version}) from the first page.` : " from the first page."] : "The app is not part of this installation."),
      el("li", {}, "Make a code for the person who will use the phone, and write the address and the code into the app: ", el("div", {class: "row"}, make("transport"), make("staff"), make("shop")), Object.values(SIDES).map(([n, t]) => el("p", {class: "muted"}, `${n}: ${t}`)))),
      el("p", {class: "muted"}, "The code works once, for ten minutes. A phone can do only what its side allows, and the server checks it each time. In a network you do not trust, use an https address.")),
    el("section", {class: "card"}, el("h2", {}, "Joined phones"), x.phones.length ? el("ul", {class: "plain"}, x.phones.map(p => el("li", {class: "source"}, el("div", {}, el("strong", {}, p.name), el("small", {}, SIDES[p.role][0]), el("small", {}, p.seen ? "Last used " + clock(p.seen) : "Not used yet")),
      el("button", {class: "quiet", onclick: guarded(async () => { await call(`phones/${p.id}/remove`, {}); toast("This phone can no longer send"); draw(); })}, "Remove")))) : el("p", {class: "muted"}, "No phone is joined."))];
}

// ---------- the two folder forms ----------
function folderForm(id, title, text, path) {
  return el("form", {class: "card", onsubmit: guarded(async () => { await call(path, path.startsWith("inbox") ? {kind: "folder", address: val(id), minutes: 1} : {path: val(id)}); toast("The folder is connected"); draw(); })}, el("h2", {}, title), el("p", {class: "muted"}, text),
    input(id, "Path of the folder", "", {required: true, placeholder: "D:\\Google Drive\\G2B"}, "On this computer. Google Drive, OneDrive and Dropbox keep such a folder the same here and in the cloud. Files are only read."), el("button", {}, "Connect"));
}
