"use strict";
// The archive: find a paper while typing, ask Patram about it, walk through the folders, and see where an invoice does not keep to what was agreed.
// How papers come in (upload, API, folder or address) is in documents.js; the search in mailboxes, Google Drive and folders is in outside.js.

const DOC = {waiting: ["running", "Waiting"], reading: ["running", "Patram reads"], ready: ["ok", "Ready"], filed: ["ok", "Filed"], failed: ["failed", "Not read"]};
const FOUND = {HIGHER: ["stop", "Price too high"], TWICE: ["stop", "Came in twice"], CHANGED: ["person", "Price changed, no memo"], UNSURE: ["person", "Compare the price"], ENDED: ["person", "Agreement has ended"], LOWER: ["none", "Price lower than agreed"], SAME: ["ok", "Price as agreed"]};
const openFinding = f => f.stop && !f.accepted;
let ARCHIVE = {at: "", q: "", answer: null};  // kept while the page redraws

const fileLink = (id, page) => `/api/library/v1/documents/${id}/file${page ? "#page=" + page : ""}`;
const pageLink = (id, page) => `/api/library/v1/pages/D${id}-${page || 1}`;
const marked = text => text.split(/(\u0001.*?\u0002)/).map(x => x.startsWith("\u0001") ? el("mark", {}, x.slice(1, -1)) : x.replace(/[\u0001\u0002]/g, ""));
const go = folder => { ARCHIVE.at = folder; draw(); };

function crumbs(folder, root) {
  const parts = folder ? folder.split("/") : [];
  return el("p", {class: "crumbs"}, [[root, ""], ...parts.map((p, i) => [p, parts.slice(0, i + 1).join("/")])].map(([name, to], i, all) => [i ? " / " : "",
    i === all.length - 1 ? el("strong", {}, name) : el("button", {type: "button", class: "link", onclick: () => go(to)}, name)]));
}

// ---------- quick search ----------
function hit(h) {
  return el("li", {class: "hit"}, el("a", {class: "shot", href: h.page ? pageLink(h.id, h.page) : fileLink(h.id), target: "_blank"}, h.pages ? el("img", {src: pageLink(h.id, h.page), alt: "", loading: "lazy"}) : ""),
    el("div", {}, el("strong", {}, h.title || h.name), el("span", {class: "muted"}, " " + [h.title && h.name, h.date].filter(Boolean).join(", ")),
      el("p", {}, h.page ? el("b", {}, `Page ${h.page}${h.pages ? " of " + h.pages : ""}${h.paper ? ", " + h.paper : ""}: `) : "", h.head ? el("span", {class: "muted"}, h.head + ": ") : "", marked(h.text)),
      el("p", {class: "muted"}, "In ", el("button", {type: "button", class: "link", onclick: () => { ARCHIVE.q = ""; go(h.folder); }}, h.folder || "the top folder"), h.also.length ? `. Also on page ${h.also.sort((a, b) => a - b).join(", ")}` : ""),
      el("p", {class: "row"}, h.page ? el("a", {href: pageLink(h.id, h.page), target: "_blank"}, "See the page") : "", el("a", {href: fileLink(h.id, h.page), target: "_blank"}, "Open the original"))));
}

async function askArchive(q) {
  const r = await call("library/v1/records", {question: q, folder: ARCHIVE.at});
  await once(async () => join(null, "library", r.id, q));
  return ARCHIVE.answer = r;
}

function searchBox(at, places) {
  const elsewhere = el("div", {class: "elsewhere", hidden: !places.length}, el("button", {type: "button", class: "quiet", onclick: () => { if (q.value.trim().length > 1) { ARCHIVE.q = q.value; lookOutside(places, q.value); } }}, "Search email and drives too"),
    el("span", {class: "muted"}, ` ${places.map(p => p.name).join(", ")}. `, el("a", {href: "#/settings/sources"}, "Connect another place")), el("div", {id: "outside", "aria-live": "polite"}));
  const out = el("div", {id: "hits", "aria-live": "polite"}), q = el("input", {type: "search", id: "find", maxlength: "200", value: ARCHIVE.q, autocomplete: "off", placeholder: "Invoice number, vehicle, supplier, article, or a question", "aria-label": "Search the archive"});
  let wait = 0, last = 0;
  const look = async () => {
    const mine = ++last, text = ARCHIVE.q = q.value;
    if (ARCHIVE.answer && ARCHIVE.answer.name === text) { out.replaceChildren(answerCard(ARCHIVE.answer)); return; }
    ARCHIVE.answer = null; if (OUT.q !== text) showOutside(places);
    if (text.trim().length < 2) { out.replaceChildren(); return; }
    try {
      const x = await call(`library/v1/find?q=${encodeURIComponent(text)}&folder=${encodeURIComponent(at)}`);
      if (mine !== last) return;
      out.replaceChildren(el("p", {class: "muted"}, x.hits.length ? `${plural(x.hits.length, ["document", "documents"])}${at ? " in this folder" : ""}, found in ${x.ms} ms.` : `Nothing found${at ? " in this folder" : ""}. Patram may still understand the question.`, x.read_as ? ` Shown for: ${x.read_as}.` : ""), el("ul", {class: "hits"}, x.hits.map(hit)));
    } catch (e) { out.replaceChildren(el("p", {}, e.message)); }
  };
  q.addEventListener("input", () => { clearTimeout(wait); wait = setTimeout(look, 150); });
  if (ARCHIVE.q) look();
  return el("section", {class: "card"}, el("form", {class: "row", onsubmit: guarded(async () => {
    if (q.value.trim().length < 3) return;
    toast("Patram looks through the pages");
    ARCHIVE.q = q.value;
    let r = null;
    try { r = await askArchive(q.value); } catch (e) { if (!places.length) throw e; toast(e.message); }
    if (r) out.replaceChildren(answerCard(r));
    if (places.length && !(r && r.result.answer)) lookOutside(places, q.value);  // no page of the archive answers it: is there one elsewhere?
  })}, q, el("button", {}, "Ask Patram")), el("p", {class: "muted"}, `The search shows papers while you type. For a question in words, English or Hindi, press “Ask Patram”.${at ? " Both look only in this folder and the folders in it." : ""}`), out, elsewhere);
}

// ---------- an invoice against what was agreed ----------
function matchCard(f) {
  const side = (title, id, page, line) => el("figure", {}, el("figcaption", {}, el("strong", {}, title), el("small", {}, line)), el("a", {href: pageLink(id, page), target: "_blank"}, el("img", {src: pageLink(id, page), alt: `${title}, page ${page}`, loading: "lazy"})),
    el("p", {}, el("a", {href: fileLink(id, page), target: "_blank"}, "Open the original")));
  const why = el("input", {type: "text", maxlength: "300", placeholder: "Reason, kept with the invoice", "aria-label": "Reason"}), inv = f.invoice;
  const folder = n => n.split("/").slice(0, -1).join(" / ");
  return el("section", {class: "card match " + FOUND[f.state][0]}, el("p", {}, badge(...FOUND[f.state]), " ", el("a", {href: "#/tx/" + f.txn}, f.txn), " ", el("span", {class: "muted"}, [inv.supplier, inv.number].filter(Boolean).join(", "))),
    el("p", {class: "answer"}, f.text), by(f.by),
    el("details", {open: openFinding(f)}, el("summary", {}, "See both papers"), el("div", {class: "pair"},
      f.paper ? side({contract: "Contract", "price memo": "Price memo", "price list": "Price list"}[f.paper.kind] || "Price paper", f.paper.id, f.paper.page, `Page ${f.paper.page}. ${folder(f.paper.name)}`) : f.other && f.other.id ? side("The invoice before", f.other.id, f.other.page, `${f.other.txn}, ${f.other.number}`) : "",
      inv.id ? side("Invoice", inv.id, inv.page, `Page ${inv.page}. ${folder(inv.name)}`) : "")),
    f.accepted ? el("p", {class: "decided"}, `A person accepted this on ${f.accepted.at.replace("T", " ")}. Reason: ${f.accepted.note}`) : f.stop ? el("div", {class: "act"}, el("p", {}, "The payment waits. Ask the supplier for a corrected invoice, or accept this one with a reason."),
      el("div", {class: "row"}, why, el("button", {class: "quiet", onclick: guarded(async () => { await call("library/v1/matches/accept", {key: f.key, note: why.value}); tried.clear(); toast("Kept. The payment may go on"); draw(); })}, "Accept this invoice"))) : "");
}

// ---------- the page ----------
async function pageArchive(turn) {
  const at = ARCHIVE.at, [places, x, p, m] = await Promise.all([call("inbox/v1/search").catch(() => []), call("library/v1/documents?folder=" + encodeURIComponent(at)), call("programs").catch(() => null), call("library/v1/matches")]);
  if (turn !== showing) return;
  const row = d => el("tr", {}, el("td", {}, el("a", {href: fileLink(d.id), target: "_blank"}, d.name), d.title ? el("small", {}, [d.number, d.title, d.date].filter(Boolean).join(", ")) : ""),
    el("td", {}, d.pages || "–"), el("td", {}, d.way, d.way === "Upload" || !d.origin ? "" : el("small", {}, d.origin)), el("td", {}, date(d.added), el("small", {}, d.added.slice(11, 16))),
    el("td", {}, badge(...DOC[d.state]), d.state === "reading" && d.pages ? el("small", {}, `${d.said || 0} of ${d.pages} pages`) : d.said ? el("small", {}, d.said) : ""),
    el("td", {}, d.way === "Track 1" ? "" : el("div", {class: "row"}, d.state === "failed" ? el("button", {class: "quiet", onclick: guarded(async () => { await call(`library/v1/documents/${d.id}/again`, {}); draw(); })}, "Try again") : "",
      el("button", {class: "quiet", "aria-label": "Remove " + d.name, onclick: guarded(async () => { await call(`library/v1/documents/${d.id}/remove`, {}); toast("Removed. The file is kept in the folder “.removed”."); draw(); })}, "Remove"))));
  const open = m.found.filter(openFinding), rest = m.found.filter(f => !openFinding(f)), empty = !x.folders.length && !x.documents.length;
  main.replaceChildren(el("section", {class: "libhead"}, el("h1", {}, "Document Library"), searchBox(at, places)),
    open.length ? el("section", {}, el("h2", {}, `Does not fit (${open.length})`), open.map(matchCard)) : "",
    el("div", {class: "stack"}, el("section", {class: "cabinet"}, crumbs(at, "Archive"),
    x.folders.length ? el("ul", {class: "folders"}, x.folders.map(f => el("li", {}, el("button", {type: "button", onclick: () => go((at ? at + "/" : "") + f.name)}, el("strong", {}, f.name), el("small", {}, plural(f.count, ["document", "documents"])))))) : el("p", {class: "muted"}, "No folder in here.")), el("div", {}, !x.documents.length && !empty ? el("p", {class: "muted"}, "Open a drawer. The papers of each truck are filed here by themselves, beside contracts, price memos and rules. Each invoice is compared with the prices that were agreed.") : "",
    x.documents.length ? table(["Document", "Pages", "Came by", "Added", "State", ""], x.documents.map(row)) : "",
    empty ? el("p", {class: "card"}, at ? "This folder is empty." : "The archive is empty. It fills by itself with the papers of each truck, and you can add your own below.") : "",
    x.samples && !at ? el("section", {class: "card"}, el("h2", {}, "Sample archive"), el("p", {}, "The invented supplier Konkan Supplies with a contract, two price memos, a rule for the gate and a freight notice in Hindi. One memo does not fit to an invoice among the samples."),
      el("button", {class: "quiet", onclick: guarded(async () => { const r = await call("library/v1/documents/samples", {}); toast(`${r.new} added`); draw(); })}, "Add the sample archive")) : "",
    rest.length ? el("details", {class: "card"}, el("summary", {}, `${plural(rest.length, ["price", "prices"])} compared, nothing to do`), rest.map(matchCard)) : "")),
    el("h2", {}, "Add documents"), addDocuments(x, p, at));
  showOutside(places);
  if (x.busy) again(); else later();
}
