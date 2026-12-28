"use strict";
// Manual Gate Clearance: a truck came, but its papers were never sent. One row for each paper that the driver really carries, each with its own file.
// What is submitted stands in the Document Inbox like a letter from email, a folder or a phone, and goes the same way from there.

const BROUGHT = {INVOICE: "Tax invoice", EWAY: "E-way bill", LORRY: "Lorry receipt", TRUCK: "Picture of the truck", SLIP: "Weighment slip", PACKING: "Packing list", MORE: "Another paper"};
const NEEDED = ["INVOICE", "EWAY", "LORRY"], ONCE = [...NEEDED, "TRUCK"];
const HANDED = {rows: null, vehicle: ""};  // what is chosen stays when the page draws itself again

function manualForm() {
  HANDED.rows = HANDED.rows || [{kind: "", file: null}];
  const list = el("ol", {class: "brought"}), say = el("p", {class: "muted", role: "status"}), send = el("button", {}, "Submit to the Document Inbox"), more = el("button", {type: "button", class: "quiet"}, "Add another document");
  const day = el("input", {type: "date", value: TODAY, max: TODAY, min: new Date(Date.parse(TODAY) - 7 * 864e5).toISOString().slice(0, 10), "aria-label": "Day of arrival"}), vehicle = el("input", {type: "text", maxlength: 20, value: HANDED.vehicle, placeholder: "MH 19 DA 2278", "aria-label": "Number of the truck", oninput: ev => { HANDED.vehicle = ev.target.value; }});
  const show = () => {
    const rows = HANDED.rows, taken = rows.map(r => r.kind);
    list.replaceChildren(...rows.map((r, i) => {
      const kind = el("select", {"aria-label": `Document ${i + 1}`, onchange: ev => { r.kind = ev.target.value; show(); }}, el("option", {value: ""}, "Choose the document"),
        Object.entries(BROUGHT).filter(([k]) => k === r.kind || !(ONCE.includes(k) && taken.includes(k))).map(([k, t]) => el("option", {value: k, selected: k === r.kind}, t)));
      const file = el("input", {type: "file", accept: "image/*,application/pdf", "aria-label": `File of document ${i + 1}`, disabled: !r.kind, onchange: ev => { if (ev.target.files[0]) { r.file = ev.target.files[0]; show(); } }});
      return el("li", {class: r.kind && r.file ? "full" : ""}, kind, el("label", {class: "button" + (r.file ? " quiet" : "") + (r.kind ? "" : " off")}, r.file ? "Change file" : "Browse file", file), el("span", {class: "filename"}, r.file ? r.file.name : r.kind ? "No file yet" : ""),
        el("button", {type: "button", class: "quiet small", "aria-label": `Remove document ${i + 1}`, onclick: () => { rows.splice(i, 1); if (!rows.length) rows.push({kind: "", file: null}); show(); }}, "Remove"));
    }));
    const full = rows.every(r => r.kind && r.file), missing = NEEDED.filter(k => !taken.includes(k)).map(k => BROUGHT[k]);
    send.disabled = !full; more.disabled = rows.length >= 8 || !rows.at(-1).kind;
    say.textContent = !rows[0].kind ? "Choose the first document that the driver carries." : !full ? "Every document needs its file before you can submit." : missing.length ? `Ready to submit. Not brought: ${missing.join(", ")}. The truck waits until a person has decided.` : "All documents are here. Ready to submit.";
  };
  more.addEventListener("click", () => { HANDED.rows.push({kind: "", file: null}); show(); list.lastElementChild.querySelector("select").focus(); });
  const sample = el("button", {type: "button", class: "quiet", onclick: guarded(async () => {  // three papers to try the form with
    HANDED.rows = await Promise.all(NEEDED.map(async k => { const name = `gate_paper_${k.toLowerCase()}.png`, r = await fetch("/api/samples/" + name); if (!r.ok) throw new Error("The sample is missing"); return {kind: k, file: new File([await r.blob()], name, {type: "image/png"})}; }));
    day.value = samples.find(s => s.file === "gate_paper_invoice.png").arrived || TODAY;
    show();
  })}, "Fill in sample documents");
  const form = el("form", {class: "card manual", onsubmit: guarded(async () => {
    const f = new FormData();
    HANDED.rows.forEach(r => { f.append("files", r.file, r.file.name); f.append("kinds", r.kind); });
    f.append("vehicle", vehicle.value.trim()); f.append("day", day.value);
    send.disabled = true;
    try { LOOK.letter = (await call("inbox/v1/manual", f)).id; } catch (e) { show(); say.textContent = e.message; return; }
    HANDED.rows = null; HANDED.vehicle = "";
    toast("The documents are in the Document Inbox");
    location.hash = "#/inbox";
  })}, el("h2", {}, "Documents from the driver"), el("div", {class: "grid2"}, el("label", {}, "Number of the truck, if you know it", vehicle), el("label", {}, "Day of arrival", day)),
    list, el("div", {class: "row"}, more, samples.some(s => s.file === "gate_paper_invoice.png") ? sample : ""), say, el("div", {class: "row"}, send));
  show();
  return form;
}
