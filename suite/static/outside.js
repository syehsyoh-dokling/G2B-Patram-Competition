"use strict";
// Papers that are not in the archive yet: search the connected mailboxes, Google Drive and folders, look at the original, and put it into the archive.

const PLACE = {email: "Email", drive: "Google Drive", disk: "Folder"};
let OUT = {q: "", got: {}};  // place -> its answer; kept while the page redraws

const outsideFile = (place, key) => `/api/inbox/v1/search/${place}/file?key=${encodeURIComponent(key)}`;

function lookOutside(places, q) {
  const mine = OUT = {q, got: Object.fromEntries(places.map(p => [p.id, {wait: true}]))};
  showOutside(places);
  places.forEach(async p => {
    try { mine.got[p.id] = await call(`outside/${p.id}?q=${encodeURIComponent(q.slice(0, 200))}`); } catch (e) { mine.got[p.id] = {error: e.message}; }
    if (OUT === mine) showOutside(places);
  });
}

async function takeIn(place, h, folder) {
  const d = await call(`outside/${place.id}/take`, {key: h.key, folder}), asked = ARCHIVE.answer && !ARCHIVE.answer.result.answer ? ARCHIVE.answer.name : "";
  h.have = {id: d.id, folder: d.name.split("/").slice(0, -1).join("/")};
  toast(d.new ? "In the archive. Patram reads it now" : "It is in the archive already");
  draw();
  for (let k = 0; k < 150; k++) {
    await new Promise(r => setTimeout(r, 1500));
    const now = await call(`library/v1/documents/${d.id}`).catch(() => ({}));
    if (now.state === "failed") { toast(now.said || "It could not be read"); break; }
    if (now.state !== "ready") continue;
    toast("Patram has read it. It counts for searches, questions and prices now");
    if (asked && ARCHIVE.q === asked) await askArchive(asked).catch(e => toast(e.message));  // the question that had no answer before
    break;
  }
  if (location.hash === "#/archive") draw();
}

function outsideHit(place, h) {
  const folder = el("input", {type: "text", maxlength: "300", value: h.folder, list: "docfolders", "aria-label": "Folder in the archive for " + h.name});
  return el("li", {class: "far"}, el("strong", {}, h.title || h.name), el("p", {class: "muted"}, [h.title && h.name, h.who, h.at && date(h.at)].filter(Boolean).join(", ")),
    h.text ? el("p", {}, el("b", {}, `Page ${h.page}: `), h.head ? el("span", {class: "muted"}, h.head + ": ") : "", marked(h.text)) : "",
    el("p", {class: "row"}, el("a", {href: outsideFile(place.id, h.key) + (h.page ? "#page=" + h.page : ""), target: "_blank"}, "Open the original"), h.link ? el("a", {href: h.link, target: "_blank", rel: "noreferrer"}, "Show in Google Drive") : "",
      h.have ? el("span", {}, "In the archive: ", el("button", {type: "button", class: "link", onclick: () => go(h.have.folder)}, h.have.folder || "the top folder")) : ""),
    h.have ? "" : el("div", {class: "row"}, folder, el("button", {type: "button", class: "quiet", onclick: guarded(() => takeIn(place, h, folder.value))}, "Put into the archive")));
}

function showOutside(places) {
  const box = document.getElementById("outside");
  if (!box) return;
  box.replaceChildren(...!OUT.q || OUT.q !== ARCHIVE.q ? [] : places.map(p => {
    const x = OUT.got[p.id] || {};
    return el("section", {}, el("h3", {}, `${PLACE[p.where]}: ${p.name}`), x.wait ? el("p", {class: "muted"}, "Searching") : x.error ? el("p", {}, x.error)
      : el("p", {class: "muted"}, x.hits && x.hits.length ? `${plural(x.hits.length, ["paper", "papers"])} in ${(x.ms / 1000).toFixed(1)} seconds.` : "Nothing found.", x.read_as ? ` Not all words were found; shown for: ${x.read_as}.` : "", x.place && x.place.busy != null ? ` This folder is still being read, ${x.place.busy} papers so far.` : ""),
      x.hits && x.hits.length ? el("ul", {class: "hits"}, x.hits.map(h => outsideHit(p, h))) : "");
  }));
}
