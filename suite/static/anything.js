"use strict";
// Upload Any Document: papers go in, Patram reads who is on them, and G2B enters it where it belongs. A paper that is not sure waits here with a filled form.

const PAPER = {waiting: ["running", "Waiting"], saving: ["running", "Waiting"], reading: ["running", "Patram reads it"], read: ["running", "Being entered"], placing: ["running", "Being entered"],
  done: ["ok", "Entered"], ask: ["person", "Look at it"], vendor: ["person", "Look at it"], failed: ["failed", "Not read"]};

async function tabAnything() {
  const x = await call("inbox/v1/anything"), vendors = x.papers.some(p => ["ask", "vendor"].includes(p.state)) ? (await call("payments/v1/vendors").catch(() => ({vendors: []}))).vendors : [];
  if (x.papers.some(p => (PAPER[p.state] || [])[0] === "running")) again();
  const send = async files => {
    const f = new FormData();
    for (const [blob, name] of files) f.append("files", blob, name);
    const got = await call("inbox/v1/anything", f), old = got.filter(g => !g.new).length;
    toast(old ? old === got.length ? "This paper was here already. See below what was entered" : `${got.length - old} added, ${old} here already` : got.length > 1 ? `${got.length} papers added` : "Added. Patram reads it now");
    draw();
  };
  const files = el("input", {type: "file", id: "anyfiles", multiple: true, accept: "image/*,application/pdf", onchange: guarded(async () => { if (files.files.length) await send([...files.files].map(f => [f, f.name])); })});
  const mine = samples.filter(s => s.module === "anything"), pick = el("select", {"aria-label": "Sample paper"}, mine.map((s, k) => el("option", {value: k}, s.title)));
  const box = el("section", {class: "card anybox"},
    el("div", {}, el("h2", {}, "Nobody has to type a profile"), el("p", {}, "Give any paper: a GST certificate, a visiting card, a cheque, an invoice, a purchase order, a contract, a price list. One PDF may hold several of them.")),
    el("div", {class: "row"}, el("label", {class: "button"}, "Choose files", files), mine.length ? pick : "", mine.length ? el("button", {class: "quiet", onclick: guarded(async () => {
      const s = mine[pick.value], r = await fetch("/api/samples/" + s.file);
      if (!r.ok) throw new Error("The sample is missing");
      await send([[await r.blob(), s.file]]);
    })}, "Use sample") : ""),
    el("dl", {class: "goes"}, [["GST certificate, visiting card", "Vendor Directory, or your Company Profile"], ["Invoice, lorry receipt", "Vendor Directory: the seller or the transport company"], ["Passbook, cancelled cheque", "Its vendor; a person confirms the account"],
      ["Purchase order, contract", "POs & Contracts, and the vendor"], ["Price list, circular, rule", "Document Library"]].map(([a, b]) => el("div", {}, el("dt", {}, a), el("dd", {}, b)))));
  return [box, x.papers.length ? el("ul", {class: "papersin"}, x.papers.map(p => paperIn(p, x, vendors))) : el("p", {class: "muted"}, "Nothing was uploaded yet.")];
}

function paperIn(p, x, vendors) {
  const path = "inbox/v1/anything/" + p.id, [look, word] = PAPER[p.state] || ["none", p.state], waits = ["ask", "vendor"].includes(p.state), v = p.values;
  const facts = Object.entries({holder: "Account holder", ...x.fields}).filter(([k]) => v[k]);
  return el("li", {class: waits ? "waits" : ""},
    el("a", {href: `/api/${path}/pages/${p.pages[0]}`, target: "_blank"}, el("img", {src: `/api/${path}/pages/${p.pages[0]}`, alt: `First page of ${p.name}`, loading: "lazy"})),
    el("div", {}, el("h3", {}, x.kinds[p.kind] || "Paper", " ", badge(look, word)), el("small", {class: "muted"}, `${p.name}${p.pages[0] > 1 || p.pages.length > 1 ? `, page ${p.pages.join(", ")}` : ""}`),
      p.places.length ? el("ul", {class: "went"}, p.places.map(q => el("li", {}, el("a", {href: q.link}, q.text)))) : "",
      p.why ? el("p", {class: waits ? "why" : "muted"}, p.why + (/[.!?]$/.test(p.why) ? "" : ".")) : "",
      waits ? paperForm(p, x, vendors, path) : facts.length ? el("dl", {class: "read"}, facts.map(([k, name]) => el("div", {}, el("dt", {}, name), el("dd", {}, v[k])))) : "",
      el("div", {class: "row"}, p.state === "failed" ? el("button", {class: "quiet", onclick: guarded(async () => { await call(path + "/again", {}); draw(); })}, "Read it again") : "",
        ["reading", "placing"].includes(p.state) ? "" : el("button", {class: "quiet small", onclick: guarded(async () => { await call(path + "/remove", {}); toast("Taken off this list. What was entered stays"); draw(); })}, "Remove from this list"))));
}

function paperForm(p, x, vendors, path) {
  const id = k => `any_${p.id}_${k}`, v = p.values;
  const kind = el("select", {id: id("kind"), onchange: () => tell()}, el("option", {value: ""}, "Choose"), Object.entries(x.kinds).map(([k, t]) => el("option", {value: k, selected: k === p.kind}, t)));
  const whose = el("select", {id: id("vendor")}, el("option", {value: ""}, "Choose"), vendors.map(w => el("option", {value: w.id}, w.name)));
  const bank = el("div", {class: "in"}, el("label", {for: id("vendor")}, "Vendor"), whose);
  const rest = el("div", {class: "values"}, Object.entries(x.fields).filter(([k]) => k !== "business").map(([k, name]) => input(id(k), name + (p.doubt.includes(k) ? " (compare)" : ""), v[k], {maxlength: 200})));
  const tell = () => { bank.hidden = kind.value !== "BANK"; rest.hidden = ["BANK", "EWAY", "RULE", "OTHER", ""].includes(kind.value); };
  tell();
  return el("form", {onsubmit: guarded(async () => {
    if (!kind.value) throw new Error("Choose what this paper is");
    if (kind.value === "BANK" && !whose.value) throw new Error("Choose the vendor");
    const values = kind.value === "BANK" ? (v.holder ? {holder: v.holder} : {}) : Object.fromEntries(Object.keys(x.fields).map(k => [k, k === "business" ? v[k] || "" : val(id(k))]).filter(([, t]) => t));
    await call(path + "/values", {kind: kind.value, values, vendor: kind.value === "BANK" ? Number(whose.value) : null});
    document.activeElement.blur(); draw();
  })}, el("div", {class: "in"}, el("label", {for: id("kind")}, "This paper is"), kind), bank, rest, el("button", {}, "Save"));
}
