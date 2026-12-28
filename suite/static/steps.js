"use strict";
// One card per step of a purchase. Every card has the same three parts: what Patram read, what the program worked out, and the answer.
// Below them stands what a person can do.

const FIELD = {OK: "ok", ACCEPT: "ok", REVIEW: "person", ABSTAIN: "person"};
const DECIDED = /decided by a person/;
const toggled = new Map();  // cards the user opened or closed, kept while the page redraws
const money = x => x == null ? "–" : "₹" + Number(x).toLocaleString("en-IN", {minimumFractionDigits: 2, maximumFractionDigits: 2});
const t = (group, k, v = {}) => ((TEXT && TEXT[group][k]) || String(k).replaceAll("_", " ")).replace(/\{(\w+)\}/g, (_, n) => v[n]);
const named = s => typeof s === "string" ? s.replace(/_/g, " ").replace(/\b(cgst|sgst|igst|gstin|hsn)\b/g, x => x.toUpperCase()) : s;
const bullets = list => el("ul", {}, list.map(x => el("li", {}, x)));
const by = who => el("p", {class: "muted"}, who === "patram" ? "Written by Patram; the program checked every number in it." : "Written by the program itself.");
const parts = (read, worked, answer) => el("ol", {class: "parts"}, [["Patram read", read], ["The program worked out", worked], ["Answer", answer]].map(([title, kids]) => el("li", {}, el("h3", {}, title), kids)));

function nextStep(txn, at, differs, transport) {  // the one thing to do now
  const {link, next, group, todo} = at;
  if (differs && (next === "payments" || link.module === "payments" && group === "you")) return el("section", {class: "now held"}, el("p", {}, "Do not pay yet: this invoice does not fit to a paper in the archive. See below."));
  if (group === "next") return el("section", {class: "now next"}, el("p", {}, `${link.summary}.`), el("button", {onclick: guarded(() => patient(() => carryOn(txn, link, next)))}, todo));
  if (group === "done") return el("section", {class: "now done"}, el("p", {}, link.summary === REMOVED ? "This bill was removed from the books." : transport ? `Goods: ${link.summary[0].toLowerCase() + link.summary.slice(1)}. The transport is still open.` : `Finished. ${link.summary}.`), el("a", {class: "button quiet", href: "#/books"}, "Open the register"));
  if (link.module === "payments" && group === "held") return el("section", {class: "now held"}, el("p", {}, `${link.summary}. ${link.summary.startsWith("Hold") ? "See why below." : ""}`));
  const text = {running: link.summary ? link.summary + "." : "Patram is reading. " + (MODE === "demo" ? "This takes a few seconds in the demo." : "This can take one to four minutes."), you: `Your turn: ${todo}${/[.]$/.test(todo) ? "" : "."}`, held: `${link.summary}. ${DECIDED.test(link.summary) ? "Use corrected papers to go on." : "Use corrected papers, or decide yourself with a reason."}`}[group];
  return el("section", {class: "now " + group}, el("p", {}, text));
}

function answerCard(r) {  // a question to the library
  const x = r.result;
  return el("article", {class: "step"}, el("h3", {}, r.name), parts(
    x.sources.length ? x.sources.map(s => el("p", {}, el("a", {href: `/api/library/v1/pages/${s.page_id}`, target: "_blank"}, `${s.number || ""} ${s.title || s.page_id}, page ${s.page}${s.pages ? " of " + s.pages : ""}`), s.document ? el("small", {}, " In " + (s.file.split("/").slice(0, -1).join(" / ") || "the archive") + ". ", el("a", {href: `/api/library/v1/documents/${s.document}/file#page=${s.page}`, target: "_blank"}, "Open the original")) : "", s.date ? el("small", {}, ` Printed ${s.date}. Later changes count only if they are in your archive.`) : "")) : el("p", {}, "The pages closest to the question."),
    x.calculated ? el("p", {}, x.evidence) : el("p", {}, x.answer ? "Found the pages that fit the question. No calculation was needed." : x.why.join(" ") || "No page gives the answer."),
    el("p", {class: "answer"}, x.answer || "Not found in the library.")));
}

function values(module, r) {
  const show = v => v == null ? "–" : typeof v === "boolean" ? (v ? "yes" : "no") : String(v);
  const rows = r.fields.map(f => module === "trucks" ? el("tr", {}, el("td", {class: "muted"}, f.paper), el("td", {}, named(f.field)), el("td", {}, show(f.value), f.again ? el("span", {class: "muted"}, " (read again)") : ""))
    : el("tr", {title: f.why || ""}, el("td", {}, named(f.field)), el("td", {}, show(f.value)), el("td", {}, badge(FIELD[f.status], f.status === "ACCEPT" ? "Accepted" : f.status === "REVIEW" ? "Check" : "Not read"))));
  return el("details", {}, el("summary", {}, "Show the values"), el("div", {class: "scroll"}, el("table", {}, el("tbody", {}, rows))));
}

// ---------- a person compares the values with the papers, corrects them and saves; then the same rules decide again ----------
function correctForm(link, r) {
  const text = v => v == null ? "" : String(v), inputs = {}, x = r.result, title = f => (f.paper ? f.paper + ": " : "") + named(f.field);
  const row = f => {
    const id = `v_${link.module}_${r.id}_${f.key}`;
    inputs[f.key] = el("input", {type: "text", id, value: text(f.value), autocomplete: "off", spellcheck: "false", placeholder: "Not read"});
    return el("div", {class: f.doubt ? "doubt" : ""}, el("label", {for: id}, title(f)), inputs[f.key]);
  };
  const before = new Set((x.edits || []).flatMap(e => e.changed.map(c => c.field))), free = f => f.doubt || before.has(f.key);
  const open = x.fields.filter(free), rest = x.fields.filter(f => !free(f)), fixed = Object.fromEntries(rest.map(f => [f.key, text(f.value)]));
  if (!open.length) return el("p", {class: "muted"}, "Patram read every value for certain, so none can be changed. If the paper is wrong, use corrected papers.");
  const note = el("input", {type: "text", maxlength: "300", placeholder: "What did you check? (kept with the change)", "aria-label": "What did you check?"});
  return el("details", {class: "correct", open: open.length > 0}, el("summary", {}, "Correct the values"), el("p", {class: "muted"}, "Only the values in doubt can be completed. Compare them with the pictures; after you save, the program checks everything again. If the papers themselves are wrong, use corrected papers instead."),
    el("form", {onsubmit: guarded(async () => {
      await call(`${link.module}/v1/records/${link.record_id}/values`, {values: {...fixed, ...Object.fromEntries(Object.entries(inputs).map(([k, i]) => [k, i.value]))}, note: note.value});
      toast("Saved and checked again");
      draw();
    })}, el("div", {class: "grid"}, open.map(row)), rest.length ? el("details", {}, el("summary", {}, `${plural(rest.length, ["value was", "values were"])} read for certain and stay`), el("dl", {class: "fixed"}, rest.map(f => el("div", {}, el("dt", {}, title(f)), el("dd", {}, text(f.value) || "–"))))) : "",
      el("div", {class: "row"}, note, el("button", {}, "Save and check again"))));
}
const edited = x => (x.edits || []).map(e => el("p", {class: "decided"}, `A person checked the values on ${clock(e.at)}: ${e.changed.length ? e.changed.map(c => `${c.field.replace(/^e\d\./, "").replaceAll("_", " ")} from ${c.from ?? "nothing"} to ${c.to ?? "nothing"}`).join("; ") : "nothing changed"}.${e.note ? " " + e.note : ""}`));

function stepCard(txn, links, link, r, current) {
  const m = MODULES[link.module], key = link.module + link.record_id, newest = links.filter(l => l.module === link.module).at(-1) === link;
  const card = el("details", {class: "card step", open: toggled.has(key) ? toggled.get(key) : current});
  card.append(el("summary", {onclick: () => toggled.set(key, !card.open)}, el("h2", {}, newest ? m.name : m.name + ", earlier papers"), badge(link.status, link.summary || WORD[link.status])));
  if (!r) card.append(el("p", {}, FRONT.who && !FRONT.who.root && !FRONT.who.looks ? "This step is not part of your role." : "This module is not running. The rest of the application keeps working."));
  else if (r.state === "removed") card.append(el("p", {}, "This record was removed in its module."));
  else card.append(el("div", {class: "sheet"}, pictures(link, r), el("div", {}, link.module === "books" ? billBody(link, r) : home(link.module) === "payments" ? payBody(link, r) : paperBody(txn, links, link, r, current))));
  card.append(el("p", {class: "muted foot"}, `Module ${link.module}, record ${link.record_id}`));
  return card;
}

function pictures(link, r) {
  const fresh = k => home(link.module) === "payments" && k ? "?" + encodeURIComponent(r.proof_at) : "";  // another photo may replace the first
  const src = link.module === "books" ? [`/books/api/bills/${link.record_id}/image`] : Array.from({length: r.pages || 1}, (_, k) => `/api/${home(link.module)}/v1/records/${link.record_id}/pages/${k + 1}${fresh(k)}`);
  return el("div", {class: "pages"}, src.map((s, k) => el("a", {href: s, target: "_blank"}, el("img", {src: s, alt: `Page ${k + 1}, open in full size`}))));
}

// ---------- what public sources say about a mistake on the truck papers; the decision stays as it is ----------
function publicSources(path) {
  const box = el("div", {}, el("p", {class: "muted"}, "Looking")), out = (href, text) => el("a", {href, target: "_blank", rel: "noreferrer"}, text);
  const list = el("details", {class: "public", ontoggle: async () => {
    if (!list.open || list.asked) return;
    list.asked = true;
    try {
      const x = await call(path + "public");
      box.replaceChildren(...x.said.map(s => el("p", {}, s)), x.circular ? el("p", {}, out(x.circular.url, x.circular.title)) : "",
        x.rulings.length ? el("ul", {class: "plain"}, x.rulings.map(r => el("li", {}, el("p", {}, out(r.url + (r.page ? "#page=" + r.page : ""), `${r.case}, ${r.number}`), ` ${r.court}, ${date(r.decided)}: ${r.said}.` + (r.written && r.right ? ` The e-way bill said ${r.written}, right was ${r.right}` + (r.differ ? ` (${r.differ} characters differ).` : ".") : "") + (r.amount ? ` Demanded: ${r.amount}` : "")),
          r.reason ? el("blockquote", {}, r.reason) : ""))) : el("p", {}, "No circular or ruling in the collection fits to these papers."),
        ...x.reported.map(r => el("p", {}, r.text + " ", out(r.url, "Read the report"))),
        x.official.length ? el("div", {}, el("p", {}, "Look the numbers up yourself. These government sites ask for a sign-in or a picture puzzle, so the program does not ask them:"),
          el("ul", {}, x.official.map(o => el("li", {}, `${o.what} ${o.value}: `, out(o.url, new URL(o.url).host))))) : "",
        el("p", {class: "muted"}, "Patram read the rulings; the program kept only what is printed in them. " + x.limit));
    } catch (e) { list.asked = false; box.replaceChildren(el("p", {}, e.message)); }
  }}, el("summary", {}, "What courts and offices say"), box);
  return list;
}

// ---------- a public report names the number of this truck; a person has to look ----------
function newsNotes(txn) {
  const box = el("div", {});
  call("library/v1/news/notes?txn=" + txn).then(all => box.replaceChildren(...all.map(n => {
    const why = el("input", {type: "text", maxlength: "300", placeholder: "What you found, kept with the note", "aria-label": "What you found"});
    return el("section", {class: "notice" + (n.looked ? " done" : "")}, el("h3", {}, n.looked ? "Report from outside, looked at" : "Report from outside: please look"), el("p", {class: "answer"}, n.text), by(n.by),
      n.sentence ? el("blockquote", {}, n.sentence) : "", el("p", {}, el("a", {href: n.url, target: "_blank", rel: "noreferrer"}, n.title), ` ${n.site}${n.date ? ", " + date(n.date) : ""}`),
      n.looked ? el("p", {class: "decided"}, `A person looked at it on ${clock(n.looked)}: ${n.remark}`) : el("div", {class: "row"}, why, el("button", {class: "quiet", onclick: guarded(async () => {
        if (!why.value.trim()) { why.focus(); throw new Error("Write what you found first"); }
        await call(`library/v1/news/notes/${n.id}/looked`, {remark: why.value});
        draw();
      })}, "I have looked at it")), el("p", {class: "muted"}, "This note does not change the decision about the papers."));
  }))).catch(() => {});
  return box;
}

// ---------- truck papers and invoices ----------
function paperBody(txn, links, link, r, current) {
  const m = MODULES[link.module], path = `${link.module}/v1/records/${link.record_id}/`, out = [];
  const act = (what, body) => guarded(async () => { await call(path + what, body); draw(); });
  const replace = current && picker(link.module, "Use corrected papers", true, async files => {
    await once(async () => join(txn, link.module, await send(link.module, files, {arrived: r.arrived}), files[0][1]));  // the truck is still the one that arrived on that day
    draw();
  });
  if (r.state === "failed") return [el("p", {}, r.error === "not in the demo" ? "The demo has saved answers for the sample papers only. Start the application with --mode hosted or --mode own for your own papers." : "Patram did not answer."),
    el("div", {class: "row"}, el("button", {class: "quiet", onclick: act("retry", {})}, "Try again"), replace)];
  if (r.state !== "ready") return el("p", {class: "muted"}, "Patram is reading these papers.");
  const x = r.result, n = x.note, sure = x.fields.filter(f => FIELD[f.status] === "ok").length, again = x.fields.filter(f => f.again).length;
  const facts = n ? n.facts.filter(f => link.module === "trucks" || !f.startsWith("Decision:")) : [];
  out.push(parts([el("p", {}, `${x.fields.length} values from ${r.pages} page${r.pages > 1 ? "s" : ""}` + (link.module === "invoices" && x.fields.length ? `; ${sure} accepted, ${x.fields.length - sure} to check.` : ", each paper four times" + (again ? `; ${again} doubtful value${again > 1 ? "s" : ""} read again.` : "."))), r.arrived === "ahead" ? el("p", {}, "The truck has not come yet: these papers were checked before the drive.") : r.arrived ? el("p", {}, `The truck arrived on ${date(r.arrived)}${x.at ? " at " + x.at.slice(11, 16) : ""}.` + (x.before ? ` Its papers were checked before the drive: ${{GO: "go", HOLD: "hold", PERSON: "a person had to look"}[x.before.decision || x.before.outcome]}.` : "")) : "", link.module !== "trucks" || r.arrived === "ahead" ? "" : !x.plate ? el("p", {class: "muted"}, "No picture of the truck was given: compare its number plate yourself.") : el("p", {}, x.plate.value ? `Number plate of the truck: ${x.plate.value}${x.plate.state === "sure" ? "" : ", not certain"}.` : "The number plate of the truck could not be read."), values(link.module, x)],
    link.module === "invoices" ? (x.why.length ? bullets(x.why.map(named)) : el("p", {}, "All checks passed.")) : [bullets(facts.length ? facts : x.why), x.why.length && facts.length ? el("details", {}, el("summary", {}, "Checks that did not pass"), bullets(x.why.map(named))) : ""],
    n ? [el("p", {class: "answer"}, n.text), by(n.by)] : el("p", {class: "answer"}, m.say[r.outcome][1])));
  if (link.module === "trucks") out.push(newsNotes(txn));
  if (link.module === "trucks" && r.outcome !== "GO") out.push(publicSources(path));
  out.push(...edited(x));
  if (r.decision) out.push(el("p", {class: "decided"}, `A person decided on ${clock(r.decided)}: ${m.say[r.decision][1]}. Reason: ${r.note}`));
  if (link.status === "ok" || !current) return out;
  const why = el("input", {type: "text", maxlength: "300", placeholder: "Reason, kept with the decision", "aria-label": "Reason"});
  if (!r.decision && x.read) out.push(correctForm(link, r));
  out.push(el("div", {class: "act"}, r.decision ? "" : el("div", {class: "row"}, why, m.choose.map(([d, text]) => el("button", {class: "quiet", onclick: guarded(async () => {
    if (!why.value.trim()) { why.focus(); throw new Error("Write a short reason first"); }
    await call(path + "decision", {decision: d, note: why.value});
    draw();
  })}, text))), el("div", {class: "row"}, replace)));
  return out;
}

// ---------- payment: a person confirms the account and approves; the money moves in a sandbox only ----------
function payBody(link, r) {
  const path = `payments/v1/records/${r.id}/`, act = (what, body) => guarded(async () => { await call(path + what, body()); draw(); });
  if (r.state === "failed") return [el("p", {}, "Patram did not answer."), el("button", {class: "quiet", onclick: act("retry", () => ({}))}, "Try again")];
  if (!r.result || ["queued", "running", "new"].includes(r.state)) return el("p", {class: "muted"}, "Patram is reading the bank details.");
  const x = r.result, b = r.bill, read = r.bank.read || r.bank, s = r.supplier, end = a => a ? "ending " + a.slice(-4) : "–", truck = b.kind === "freight", who = truck ? "transport company" : "supplier";
  const out = [parts([truck ? el("p", {}, `The lorry receipt ${b.invoice_number} of ${b.supplier_name}. It is no bill, so a person gives the account.`) : el("p", {}, {sure: `Bank details on the bill: ${read.holder || "no name"}, account ${read.account}, IFSC ${read.ifsc}.`, none: "The bill shows no bank details.", doubt: "The bank details on the bill could not be read with certainty."}[read.state]),
      truck ? el("p", {class: "muted"}, `Worked out from the agreed price: ${money(b.grand_total)}. `, el("a", {href: "#/freight"}, "Freight & Rates")) : el("p", {class: "muted"}, `From the books: ${b.supplier_name || "supplier"}, invoice ${b.invoice_number || "without a number"}, ${money(b.grand_total)}.`),
      r.proof ? el("p", {}, r.proof.state === "sure" ? `Passbook or cheque: ${r.proof.holder || "no name"}, account ${r.proof.account}, IFSC ${r.proof.ifsc}.` : "Passbook or cheque: not read with certainty.") : ""],
    [x.proof ? el("p", {}, x.proof.replace(/^It/, "The passbook or cheque")) : "", x.why.length ? bullets(x.why.map(named)) : el("p", {}, truck ? "The truck passed the gate, the account is the one saved for this transport company, and this lorry receipt was not paid before." : "The steps before passed, the account is the one saved for this supplier, and this invoice was not paid before."),
      !truck && x.account && read.state === "sure" && (read.account !== x.account.account || read.ifsc !== x.account.ifsc) ? el("p", {class: "decided"}, `The bill itself asks for the account ${end(read.account)}. A person confirmed the account ${end(x.account.account)} instead, and the money goes there.`) : "",
      el("p", {}, x.due ? [el("strong", {}, `Last day to pay: ${date(x.due)}${x.late ? " (passed)" : ""}`), `, ${x.due_why}.`] : `No last day to pay is known for this ${who}.`)],
    [el("p", {class: "answer"}, x.note.text), by(x.note.by)])];
  if (r.approved) out.push(el("p", {class: "decided"}, `${r.auto ? "Approved by the rule for automatic payment" : "A person approved"} on ${date(r.approved)}: ${money(r.instruction.amount)} to ${r.instruction.pay_to}, account ${r.instruction.account_number}, IFSC ${r.instruction.ifsc}.${r.approve_note ? " Reason: " + r.approve_note : ""}`));
  if (r.transfer) out.push(el("ol", {class: "way"}, [["Order sent", r.transfer.id || r.state === "paid"], ["Accepted by the bank", ["SCHEDULED", "PROCESSING", "SENT", "PAID", "FAILED"].includes(r.transfer.status)], ["Sent to the account", ["SENT", "PAID"].includes(r.transfer.status)], [r.state === "returned" ? "Returned" : "Arrived", ["paid", "returned"].includes(r.state)]]
    .map(([text, done], k) => el("li", {class: k === 3 && r.state === "returned" ? "back" : done ? "done" : ""}, text))), el("p", {class: "muted"}, `${r.transfer.bank}: a test, no real money. Order ${r.transfer.request_id}.${r.state === "paying" && r.transfer.why ? " Waiting: " + r.transfer.why + "." : ""}${r.state === "paying" && r.transfer.status === "SCHEDULED" ? " The bank has the order but has not sent it yet. You can leave this page." : ""}${r.transfer.ifsc_used ? ` The invented IFSC was replaced by ${r.transfer.ifsc_used}, because this bank checks the branch.` : ""}`));
  if (r.state === "paid") out.push(el("p", {}, `Paid on ${date(r.paid)}. Reference of the bank: ${r.reference}`));
  if (r.state === "returned") out.push(el("p", {class: "decided"}, `The payment did not go through: ${r.transfer.why}.`));
  if (r.state === "rejected") out.push(el("p", {class: "decided"}, `A person decided not to pay. Reason: ${r.rejected}`));
  if (r.transfer) out.push(bankLog(r));
  if (!["ready", "approved", "returned"].includes(r.state)) return out;
  const way = wayPicker(r.banks, r.transfer && r.transfer.way);
  const word = (label, hint) => el("input", {type: "text", maxlength: "300", placeholder: hint, "aria-label": label});
  const why = word("Reason", r.state === "approved" ? "Reason, if it must not be paid" : x.outcome === "READY" ? "Reason (only needed to refuse)" : "Reason, kept with the decision");
  const refuse = el("button", {class: "quiet", onclick: act("reject", () => ({note: why.value}))}, "Do not pay"), todo = el("div", {class: "act"});
  const passbook = async (blob, name) => { const f = new FormData(); f.append("files", blob, name); await call(path + "proof", f); draw(); };
  const file = el("input", {type: "file", accept: "image/*,application/pdf", "aria-label": "Passbook or cancelled cheque", onchange: guarded(async () => { if (file.files.length) await passbook(file.files[0], file.files[0].name); })});
  const mine = samples.filter(q => q.module === "proof"), pick = el("select", {"aria-label": "Sample passbook"}, mine.map((q, k) => el("option", {value: k}, q.title)));
  const proof = el("section", {}, el("h3", {}, r.proof ? "Use another passbook or cheque" : `Passbook or cancelled cheque of the ${who}`), el("p", {class: "muted"}, `Patram reads the photo${truck ? "" : " and compares it with the bill"}. It does not replace your own check.`),
    el("div", {class: "row"}, el("label", {class: "button quiet"}, "Choose a photo", file), pick, el("button", {type: "button", class: "quiet", onclick: guarded(async () => { const q = mine[pick.value], a = await fetch("/api/samples/" + q.file); if (!a.ok) throw new Error("The sample is missing"); await passbook(await a.blob(), q.file); })}, "Use sample")));
  if (r.state === "returned") {
    todo.append(el("p", {}, `Ask the ${who} for the right account and save it here. If the account is right, send the payment again.`), el("div", {class: "row"}, el("button", {class: "quiet", onclick: act("pay", () => ({bank: way.value}))}, "Send it again"), way), proof, accountForm(r, read, s, act));
  } else if (r.state === "approved") {
    const ref = word("Reference of the bank", "Reference of the bank (UTR)");
    todo.append(el("p", {}, "Approved, and not sent yet."), el("div", {class: "row"}, el("button", {onclick: act("pay", () => ({bank: way.value}))}, "Pay through"), way), el("p", {}, "Or pay at your own bank with these details and write the reference here."), el("div", {class: "row"}, el("a", {class: "button quiet", href: `/api/${path}instruction.csv`, download: ""}, "Download the instruction"), ref, el("button", {class: "quiet", onclick: act("paid", () => ({note: ref.value}))}, "Mark as paid")));
  } else if (x.need.length && !x.blocked) todo.append(proof, accountForm(r, read, s, act));
  else if (!x.blocked) todo.append(el("div", {class: "row"}, el("button", {onclick: act("approve", () => ({note: why.value, pay: true, bank: way.value}))}, `Approve and pay ${money(b.grand_total)}`), way, el("button", {class: "quiet", onclick: act("approve", () => ({note: why.value}))}, "Approve only")),
    el("p", {class: "muted"}, `To the account ${end(x.account.account)}. Both ways are sandboxes: a test, no real money.`),
    x.not_automatic ? el("p", {class: "muted"}, `Not paid automatically: ${x.not_automatic.join(" ")} `, el("a", {href: "#/settings/payments"}, "Payment Automation")) : "");
  todo.append(el("div", {class: "row"}, why, refuse));
  return [...out, todo];
}

const wayPicker = (banks, now) => el("select", {"aria-label": "Through which bank"}, Object.entries(banks).map(([k, name]) => el("option", {value: k, selected: k === now}, name)));

function bankLog(r) {  // what the bank answered, word for word
  const box = el("div", {class: "scroll"});
  return el("details", {ontoggle: guarded(async ev => {
    if (!ev.target.open || box.childNodes.length) return;
    const rows = await call(`payments/v1/records/${r.id}/bank-log`);
    box.replaceChildren(...rows.map(x => el("div", {}, el("p", {}, el("strong", {}, `${clock(x.at)} ${x.bank}: ${x.status || "answer"}`), ` (HTTP ${x.http}, ${x.call}${x.trace ? ", trace " + x.trace : ""})`), el("pre", {}, JSON.stringify(x.answer, null, 1)))));
  })}, el("summary", {}, "Answers of the bank"), box);
}

function accountForm(r, read, s, act) {
  const text = (id, label, value, hint) => [el("label", {for: id}, label), el("input", {type: "text", id, value: value || "", placeholder: hint || "", autocomplete: "off", spellcheck: "false"})];
  const at = r.id, size = el("select", {id: "size" + at}, [["unknown", "Not known"], ["small", "Micro or small maker or service provider (Udyam)"], ["other", "Medium or large firm, or a trader"]].map(([v, t]) => el("option", {value: v, selected: s && s.size === v}, t)));
  const agree = r.proof && r.proof.state === "sure" && r.proof.account === read.account && r.proof.ifsc === read.ifsc;
  const changed = s && read.state === "sure" || r.state === "returned", get = id => form.querySelector("#" + id + at).value.trim();
  const form = el("form", {class: "confirm account", onsubmit: act("account", () => ({holder: get("holder"), account: get("account"), ifsc: get("ifsc"), size: size.value, agreed_days: get("days") ? Number(get("days")) : null, how: get("how")}))},
    el("h3", {}, `Confirm the account of the ${r.bill.kind === "freight" ? "transport company" : "supplier"}`), changed && s ? el("p", {class: "muted"}, `Saved so far: ${s.holder}, account ${s.account}, IFSC ${s.ifsc}.`) : "",
    text("holder" + at, "Account holder", read.holder || (s && s.holder) || r.bill.supplier_name), text("account" + at, "Account number", changed ? "" : agree || !r.proof ? read.account || (s && s.account) : "", "Type it as they told you"),
    text("ifsc" + at, "IFSC", changed ? "" : read.ifsc || (s && s.ifsc)), el("label", {for: "size" + at}, "What kind of company is it?"), size,
    text("days" + at, "Days to pay, if agreed in writing", s && s.agreed_days ? String(s.agreed_days) : "", "Empty if nothing is agreed"), text("how" + at, "How did you check it?", "", "For example: called the number on our first order"),
    el("button", {}, "Save this account"));
  return form;
}

function autoCard(rule) {  // a standing approval of a person: only for accounts that were paid before
  const num = (label, v) => el("input", {type: "number", min: "1", step: "1", value: v, "aria-label": label}), one = num("Limit for one bill", rule.limit), day = num("Limit for one day", rule.day_limit), way = wayPicker(rule.banks, rule.bank);
  const send = more => call("payments/v1/auto", {on: rule.on, bank: way.value, limit: Number(one.value), day_limit: Number(day.value), ...more});
  const two = el("input", {type: "checkbox", checked: rule.two, onchange: guarded(async () => { await send({two: two.checked}); toast(two.checked ? "A new account now needs two people" : "One person is enough again"); })});
  const save = on => guarded(async () => { await send({on}); toast(on ? "Automatic payment is on" : "Automatic payment is off"); draw(); });
  return el("section", {class: "card " + (rule.on ? "on2" : "off")}, el("h2", {}, "Automatic payment ", badge(rule.on ? "ok" : "none", rule.on ? "On" : "Off")),
    el("p", {}, "A bill is paid without asking you only if all five hold. Everything else waits for you."), el("ol", {class: "chain"}, ["Every step before passed", "The bill shows the saved account", "An earlier payment to this account arrived", "The invoice was not paid before", "Both limits are kept"].map(x => el("li", {}, x))),
    el("div", {class: "limits"}, el("meter", {min: "0", max: String(rule.day_limit), value: String(rule.spent_today), "aria-label": "Paid automatically today"}), el("p", {class: "muted"}, `${money(rule.spent_today)} of ${money(rule.day_limit)} used today. Payments go to a sandbox: a test, no real money. While it is on, this page also takes a purchase that passed a step to the next one.`)),
    el("div", {class: "row"}, el("label", {}, "At most for one bill (₹) ", one), el("label", {}, "At most for one day (₹) ", day), el("label", {}, "Through ", way)),
    el("div", {class: "row"}, rule.on ? [el("button", {onclick: save(true)}, "Save the limits"), el("button", {class: "quiet", onclick: save(false)}, "Switch off")] : el("button", {onclick: save(true)}, "Switch on")),
    el("label", {class: "tick"}, two, el("span", {}, "Two people for a new account", el("small", {}, " Whoever confirmed a new account cannot release the first payment to it. Needs a second user who may release payments."))));
}

// ---------- a bill for the books: the same calls as the page of the books module ----------
const AMOUNTS = ["taxable_value", "cgst", "sgst", "igst", "round_off", "grand_total"];
const shown = (f, v) => v == null ? "" : AMOUNTS.includes(f) ? Number(v).toFixed(2) : String(v);

function confirmField(b, f) {
  const x = b.fields[f], was = shown(f, x.value), id = `f_${b.id}_${f}`;
  const input = el("input", {type: "text", id, value: was, autocomplete: "off", spellcheck: "false", oninput: () => { save.textContent = input.value === was && was ? "Matches the bill" : "Save"; }});
  const set = value => guarded(async () => {
    const r = await call(`books/api/bills/${b.id}/field`, {field: f, value: value === undefined ? input.value : value});
    if (r.fields[f].status === "check") toast(t("why", r.fields[f].why));
    draw();
  });
  const save = el("button", {}, was ? "Matches the bill" : "Save");
  return el("form", {class: "confirm", onsubmit: set()}, el("label", {for: id}, t("field", f)), x.why ? el("p", {class: "muted"}, t("why", x.why)) : "",
    el("div", {class: "row"}, input, save, x.other != null ? el("button", {type: "button", class: "quiet", onclick: () => { input.value = shown(f, x.other); input.dispatchEvent(new Event("input")); }}, "Also seen: " + shown(f, x.other)) : "",
      f.endsWith("gstin") ? el("button", {type: "button", class: "quiet", onclick: set("")}, "None on the bill") : ""));
}

function billBody(link, b) {
  const act = (what, body) => guarded(async () => { await call(`books/api/bills/${b.id}/${what}`, body); draw(); });
  if (b.state === "failed") return [el("p", {}, t("error", b.error)), el("button", {class: "quiet", onclick: act("retry", {})}, "Try again")];
  if (!b.fields) return el("p", {class: "muted"}, "Patram is reading this bill.");
  const names = Object.keys(b.fields), reasons = [...new Set([...b.itc_why, ...b.warnings])].map(c => t("why", c)), hold = b.itc === "blocked";
  const inBooks = b.state === "done", letter = el("div", {"aria-live": "polite"});
  const table = el("details", {}, el("summary", {}, "Show the values"), el("div", {class: "scroll"}, el("table", {}, el("tbody", {}, names.map(f => el("tr", {}, el("td", {}, t("field", f)), el("td", {}, AMOUNTS.includes(f) ? money(b.values[f]) : b.values[f] ?? "none printed"),
    el("td", {}, badge(b.doubt.includes(f) ? "person" : "ok", b.doubt.includes(f) ? "Confirm" : b.fields[f].status === "person" ? "Confirmed" : "Accepted"))))))));
  const out = [parts([el("p", {}, `${names.length} values from the bill; ${b.doubt.length ? b.doubt.length + " to confirm." : "none left to confirm."}`), table],
    [el("p", {}, `Input tax credit: ${t("ui", "itc_" + b.itc, {tax: money(b.tax)})}.`), reasons.length ? bullets(reasons) : el("p", {}, "The amounts, the tax and the GSTINs fit together.")],
    [el("p", {class: "answer"}, inBooks ? `This bill is in the purchase register${hold ? ", with its tax credit on hold" : ""}.` : b.duplicate ? "This bill may be in the books already." : b.doubt.length ? "Not in the books yet: some values must be confirmed." : "Not in the books yet: please confirm the entry."), by("engine"), letter,
      hold && !b.doubt.length ? el("button", {class: "quiet", onclick: guarded(async () => {
        const n = await call(`books/api/bills/${b.id}/note`, {});
        letter.replaceChildren(el("strong", {}, n.to === "supplier" ? "Message to the supplier" : "Note for you"), el("textarea", {rows: "5", "aria-label": "Message"}, n.text), by(n.by), el("p", {class: "muted"}, "Nothing is sent. Read it, change it and copy it."));
      })}, "Write a message about this bill") : ""])];
  if (inBooks) return out;
  const todo = el("div", {class: "act"});
  if (b.duplicate) todo.append(el("p", {}, t("ui", b.duplicate.kind === "maybe" ? "dup_maybe" : "dup_sure", {n: b.duplicate.of})),
    el("div", {class: "row"}, el("button", {onclick: act("duplicate", {keep: false})}, "Remove this copy"), el("button", {class: "quiet", onclick: act("duplicate", {keep: true})}, "Keep both")));
  todo.append(...b.doubt.map(f => confirmField(b, f)));
  if (!b.doubt.length && !b.duplicate) todo.append(el("button", {onclick: act("done", {})}, hold ? "Put in the books, credit on hold" : "Put in the books"));
  todo.append(el("p", {}, el("a", {href: "#/books/" + b.id}, "Open this bill in the books"), " to see every value and the GST rates."));
  return [...out, todo];
}
