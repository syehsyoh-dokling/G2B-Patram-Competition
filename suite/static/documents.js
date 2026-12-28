"use strict";
// Three ways into the archive: upload, API, and an address on this computer or in the network.

const NEWS = {"TWO TRUCKS": "two trucks with this number", "WRONG PLATE": "plate of another vehicle", "WRONG PAPER": "written wrongly on papers", "OTHER TROUBLE": "stopped for another reason", "NO TROUBLE": "nothing wrong reported"};
let NEWKEY = null;  // shown once, right after it was made

function addDocuments(x, p, at) {
  const files = el("input", {type: "file", id: "docfiles", multiple: true, required: true, accept: ".pdf,.jpg,.jpeg,.png"});
  const upload = el("form", {class: "card", onsubmit: guarded(async () => {
    const f = new FormData();
    for (const one of files.files) f.append("files", one);
    f.append("folder", val("docfolder"));
    const got = await call("library/v1/documents", f), bad = got.filter(g => g.state === "refused"), same = got.filter(g => g.id && !g.new).length;
    toast([`${got.filter(g => g.new).length} added`, same ? `${same} were here already` : "", ...bad.map(b => b.why)].filter(Boolean).join(". "));
    files.value = ""; draw();
  })}, el("h2", {}, "1. Upload"), el("p", {class: "muted"}, "PDF, scan or photo. The archive is an ordinary folder; you can also put files and folders there yourself:"), el("p", {}, el("code", {}, x.root)),
    el("div", {class: "in"}, el("label", {for: "docfiles"}, "Files"), files), input("docfolder", "Folder in the archive", at, {maxlength: 300, list: "docfolders", placeholder: "General"}, "A new name makes a new folder"), el("datalist", {id: "docfolders"}, x.suggest.map(v => el("option", {value: v}))), el("button", {}, "Upload"));

  const here = p && p.addresses[0] || location.origin;  // p is null for an account below root, which has no keys for programs
  const api = !p ? "" : el("section", {class: "card"}, el("h2", {}, "2. API"), el("p", {class: "muted"}, "Another program, such as your accounting or your scanner software, hands documents over by itself. Its key can add documents and ask whether they are read. It cannot open them. The same key can hand over purchase orders and contracts, see POs & Contracts."),
    el("form", {class: "row", onsubmit: guarded(async () => { const name = val("progname"); NEWKEY = {name, key: (await call("programs", {name})).key}; document.getElementById("progname").value = ""; draw(); })},
      input("progname", "Name of the program", "", {required: true, maxlength: 60, placeholder: "Scanner in the office"}), el("button", {class: "quiet"}, "Make a key")),
    NEWKEY ? el("div", {role: "status"}, el("p", {}, `Key for ${NEWKEY.name}. It is shown only now:`), el("p", {}, el("code", {}, NEWKEY.key)), el("button", {type: "button", class: "quiet", onclick: () => { NEWKEY = null; draw(); }}, "I have copied it")) : "",
    el("pre", {}, `curl -X POST ${here}/api/documents \\\n  -H "Authorization: Bearer YOUR_KEY" \\\n  -F "files=@memo.pdf" -F "folder=General"`),
    p.addresses.length ? "" : el("p", {class: "muted"}, "Now only programs on the computer of G2B can reach this address. Whoever runs G2B starts it with ", el("code", {}, "--phone"), " to open it for your network."),
    p.programs.length ? el("ul", {class: "plain"}, p.programs.map(g => el("li", {class: "source"}, el("div", {}, el("strong", {}, g.name), el("small", {}, g.seen ? "Last used " + clock(g.seen) : "Not used yet")),
      el("button", {class: "quiet", onclick: guarded(async () => { await call(`programs/${g.id}/remove`, {}); toast("This key no longer works"); draw(); })}, "Remove")))) : "");

  const often = el("select", {id: "docoften"}, [[1, "Every minute"], [15, "Every 15 minutes"], [60, "Every hour"], [1440, "Every day"], [0, "Only when I ask"]].map(([v, t]) => el("option", {value: v, selected: v === 15}, t)));
  const place = el("form", {class: "card", onsubmit: guarded(async () => { const r = await call("library/v1/places", {address: val("docaddress"), minutes: Number(often.value)}); document.getElementById("docaddress").value = ""; toast("Connected: " + r.said); draw(); })},
    el("h2", {}, `${p ? 3 : 2}. Folder or address`), el("p", {class: "muted"}, "A folder on this computer or on a server in your network, or a web address in your network: one file, or a page that lists files. New files are fetched by themselves; nothing is changed there."),
    input("docaddress", "Folder or address", "", {required: true, placeholder: "\\\\server\\circulars  or  http://192.168.1.10/circulars/"}, "Places that need a login: open them in Windows first, or use the API"), el("div", {class: "in"}, el("label", {for: "docoften"}, "Look for new files"), often), el("button", {}, "Connect"),
    x.sources.length ? el("ul", {class: "plain"}, x.sources.map(s => el("li", {class: "source"}, el("div", {}, el("strong", {}, s.address), el("small", {}, `${s.said || "Not looked at yet"}${s.checked ? ", " + s.checked.slice(0, 16).replace("T", " ") : ""}`)),
      el("div", {class: "row"}, el("button", {type: "button", class: "quiet", onclick: guarded(async () => { toast((await call(`library/v1/places/${s.id}/check`, {})).said); draw(); })}, "Check now"),
        el("button", {type: "button", class: "quiet", onclick: guarded(async () => { await call(`library/v1/places/${s.id}/remove`, {}); toast("Disconnected. Its documents stay."); draw(); })}, "Remove"))))) : "");

  const reports = el("div", {}), link = input("newslink", "Link of the report", "", {type: "url", required: true, placeholder: "https://"}, "A public page that prints the number of a truck");
  const showNews = async () => { const w = await call("library/v1/news"); reports.replaceChildren(el("ul", {class: "plain"}, w.reports.map(r => el("li", {class: "source"}, el("div", {}, el("a", {href: r.url, target: "_blank", rel: "noreferrer"}, r.title), el("small", {}, `${r.site}${r.date ? ", " + date(r.date) : ""}: ${r.numbers.map(n => n.printed + " (" + (NEWS[n.kind] || "not certain, a person reads it") + ")").join(", ")}`)),
      el("button", {type: "button", class: "quiet", onclick: guarded(async () => { await call(`library/v1/news/${r.id}/remove`, {}); await showNews(); })}, "Remove")))),
    el("p", {class: "muted"}, `Compared too: ${w.rulings.map(r => r.printed).join(", ")}, named in court rulings.`)); };
  showNews().catch(() => {});
  const newsForm = el("form", {class: "card", onsubmit: guarded(async () => { const r = await call("library/v1/news", {url: val("newslink")}); document.getElementById("newslink").value = ""; toast(`${r.numbers.length} truck number${r.numbers.length > 1 ? "s" : ""} read`); await showNews(); })},
    el("h2", {}, "News about a truck"), el("p", {}, "Give the link of a news report. Patram reads what it says about each truck number. Every truck with the same number then gets a note that a person has to look at."), link, el("button", {}, "Read it"), reports);

  return el("div", {}, x.live ? "" : el("p", {class: "card"}, "This is the demo: new documents are kept and can be found by name, but Patram cannot read them. Choose where Patram runs under ", el("a", {href: "#/settings/model"}, "Settings"), "."),
    x.trucks ? el("section", {class: "card"}, el("h2", {}, "Rules for trucks"), el("p", {}, "Official documents from India: how heavy a truck may be, how long an e-way bill is valid, small mistakes in it, the price of diesel, and rulings of the Allahabad High Court about wrong e-way bills."),
      el("button", {class: "quiet", onclick: guarded(async () => { const r = await call("library/v1/documents/trucks", {}); toast(`${r.new} added`); draw(); })}, "Add them")) : "",
    newsForm, el("div", {class: "two"}, upload, api, place));
}
