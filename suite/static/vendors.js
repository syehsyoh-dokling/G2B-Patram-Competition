"use strict";
// Vendors: the companies we buy from and those that drive for us, with their email addresses, contracts and bank account. Without a confirmed account no bill of theirs is paid.

const VSORTS = ["Contracts", "Price memos", "Other papers"];
const accountEnd = a => `${a.holder}, account ending ${a.account.slice(-4)}, IFSC ${a.ifsc}`;

async function pageVendors(turn, id) {
  if (id === "new") return pageVendorNew(turn);
  if (/^\d+$/.test(id || "")) return pageVendor(turn, id);
  const x = await call("payments/v1/vendors");
  if (turn !== showing) return;
  main.replaceChildren(el("div", {class: "head"}, el("div", {}, el("h1", {}, "Vendor Directory"), el("p", {class: "muted"}, "Whom you buy from, and who drives for you. A bill is only paid to the account that a person confirmed here.")), el("a", {class: "button", href: "#/vendors/new"}, "Add a vendor")),
    x.vendors.length ? el("ul", {class: "index"}, x.vendors.map(v => vendorCard(v, x.kinds))) : el("p", {class: "card"}, "No vendor yet. Add the first one before its truck comes."),
    x.met.length ? el("section", {}, el("h2", {}, "Known from their bills"), el("p", {class: "muted"}, "Their account was confirmed while a bill was paid. Add them to keep email, contracts and passbook together."), el("ul", {class: "index"}, x.met.map(m => el("li", {class: "met " + m.kind}, el("b", {class: "mono", "aria-hidden": "true"}, initials(m.name)), el("strong", {}, m.name), el("small", {}, m.gstin || x.kinds[m.kind]),
      el("button", {class: "quiet", onclick: guarded(async () => { location.hash = "#/vendors/" + (await call("payments/v1/vendors", {name: m.name.replace(/ \(SYNTHETIC\)/, ""), kind: m.kind, gstin: m.gstin || ""})).id; })}, "Add"))))) : "");
  if (x.vendors.some(v => v.proof_state === "reading")) again();
}

function vendorForm(v, kinds, done) {
  const kind = el("select", {id: "v_kind", disabled: !!v.id, onchange: () => tell()}, Object.entries(kinds).map(([k, t]) => el("option", {value: k, selected: k === v.kind}, t))), hint = el("small", {});
  const tell = () => { hint.textContent = kind.value === "goods" ? "Bills are recognised by the GSTIN" : "Lorry receipts are recognised by the name, so write it as it is printed there"; };
  tell();
  return el("form", {class: "card", onsubmit: guarded(async () => done(await call("payments/v1/vendors" + (v.id ? "/" + v.id : ""), {kind: kind.value, name: val("v_name"), gstin: val("v_gstin"), contact: val("v_contact"), phone: val("v_phone"), emails: val("v_emails").split(/[\s,;]+/).filter(Boolean), note: val("v_note")})))},
    el("h2", {}, v.id ? "Details" : "1. Who is it?"), el("div", {class: "in"}, el("label", {for: "v_kind"}, "Kind"), kind, hint), input("v_name", "Name", v.name, {required: true, maxlength: 200, readonly: !!v.id && v.kind === "transport"}), input("v_gstin", "GSTIN", v.gstin, {maxlength: 20, readonly: !!v.id && v.kind === "goods"}),
    input("v_emails", "Email addresses", (v.emails || []).join(", "), {placeholder: "sales@vendor.in, accounts@vendor.in"}, "From where this vendor sends its papers"), input("v_contact", "Person to talk to", v.contact, {maxlength: 120}), input("v_phone", "Phone", v.phone, {maxlength: 40}), input("v_note", "Note", v.note, {maxlength: 500}), el("button", {}, v.id ? "Save" : "Save and go on"));
}

let WANTED = null;  // the vendor of an order that is not on the list yet
async function pageVendorNew(turn) {
  const {kinds} = await call("payments/v1/vendors");
  if (turn !== showing) return;
  main.replaceChildren(el("p", {}, el("a", {href: "#/vendors"}, "All vendors")), el("h1", {}, "New vendor"), vendorForm({kind: "goods", ...WANTED}, kinds, v => { WANTED = null; location.hash = "#/vendors/" + v.id; }));
}

async function pageVendor(turn, id) {
  const [v, {kinds, vendors}] = await Promise.all([call("payments/v1/vendors/" + id), call("payments/v1/vendors")]), path = "payments/v1/vendors/" + id;
  const [papers, rule, bought] = await Promise.all([call(`library/v1/vendor?gstin=${v.gstin && v.kind === "goods" ? v.gstin : ""}&name=${encodeURIComponent(v.name)}`).catch(() => null), call("inbox/v1/rule").catch(() => null), v.kind === "goods" ? call("report?vendor=" + v.gstin).catch(() => null) : null]);
  if (turn !== showing) return;

  // email: papers from these addresses may start by themselves
  const known = rule && v.emails.length && v.emails.every(m => rule.known.map(k => k.toLowerCase()).includes(m));
  const mail = v.emails.length && rule ? el("p", {}, known ? "Papers from these addresses count as papers of a known sender. " : "These addresses are not on the list of known senders yet. ", known ? rule.start ? "They start by themselves." : el("a", {href: "#/settings/mails"}, "Switch on “Start by itself”")
    : FRONT.who.root ? el("button", {class: "quiet", onclick: guarded(async () => { await call("inbox/v1/rule", {...rule, known: [...new Set([...rule.known, ...v.emails])]}); toast("Added to the known senders"); draw(); })}, "Add them") : "The root account can add them.") : "";

  // papers of this vendor
  const files = el("input", {type: "file", id: "v_files", multiple: true, accept: "image/*,application/pdf"}), sort = el("select", {id: "v_sort"}, VSORTS.map(s => el("option", {value: s}, s)));
  const docs = papers ? el("section", {class: "card"}, el("h2", {}, "Contracts and price memos"), el("p", {class: "muted"}, "Patram reads every page. Each invoice of this vendor is then compared with the price that was agreed."),
    papers.documents.length ? el("ul", {class: "plain"}, papers.documents.map(d => el("li", {class: "source"}, el("div", {}, el("a", {href: `/api/library/v1/documents/${d.id}/file`, target: "_blank"}, d.name), el("small", {}, d.folder.slice(papers.folder.length + 1))), badge({ready: "ok", failed: "failed"}[d.state] || "running", {ready: "Read by Patram", failed: "Not read"}[d.state] || "Being read")))) : el("p", {}, "No paper yet."),
    el("form", {class: "row", onsubmit: guarded(async () => { if (!files.files.length) throw new Error("Choose a file first"); const f = new FormData(); for (const x of files.files) f.append("files", x, x.name); f.append("folder", `${papers.folder}/${sort.value}`); await call("library/v1/documents", f); files.value = ""; toast("Patram reads it now"); draw(); })}, el("label", {}, "Kind of paper", sort), el("label", {}, "Files", files), el("button", {class: "quiet"}, "Upload")),
    papers.live ? "" : el("p", {class: "muted"}, "Demo: new papers are kept, but Patram cannot read them.")) : "";

  // the bank account: Patram reads the passbook, a person confirms
  const p = v.proof, sure = p && p.state === "sure", mine = samples.filter(s => s.module === "proof"), pick = el("select", {"aria-label": "Sample passbook"}, mine.map((s, k) => el("option", {value: k}, s.title)));
  const send = async (blob, name) => { const f = new FormData(); f.append("files", blob, name); await call(path + "/passbook", f); draw(); }, photo = el("input", {type: "file", id: "v_photo", accept: "image/*,application/pdf", onchange: guarded(async () => { if (photo.files.length) await send(photo.files[0], photo.files[0].name); })});
  const size = el("select", {id: "a_size"}, [["unknown", "Not known"], ["small", "Micro or small enterprise"], ["other", "Neither"]].map(([k, t]) => el("option", {value: k, selected: v.account && v.account.size === k}, t))), same = sure && v.account && p.account === v.account.account && p.ifsc === v.account.ifsc;
  const said = {read: sure ? `Patram read: ${p.holder || "no name"}, account ${p.account}, IFSC ${p.ifsc}.` : "Patram could not read this page with certainty. Type the account from the original.", demo: "Demo: Patram has saved answers for the sample passbooks only.", failed: "Patram did not answer. Add the photo again."}[v.proof_state];
  const bank = el("section", {class: "card"}, el("h2", {}, "Bank account"), v.account ? el("p", {}, badge("ok", "Confirmed"), " ", accountEnd(v.account), `. Checked on ${date(v.account.confirmed)}: ${v.account.how}.`) : el("p", {}, badge("person", "Not confirmed"), " Until a person confirms it, bills of this vendor wait before the payment."),
    el("div", {class: "two"}, el("div", {}, el("h3", {}, "Passbook or cancelled cheque"), v.proof_at ? el("a", {href: "/api/" + path + "/passbook?" + encodeURIComponent(v.proof_at), target: "_blank"}, el("img", {class: "page", src: "/api/" + path + "/passbook?" + encodeURIComponent(v.proof_at), alt: "Passbook or cheque of this vendor"})) : "",
        v.proof_state === "reading" ? el("p", {}, badge("running", "Patram reads it twice")) : said ? el("p", {}, said) : "", v.other_name ? el("p", {}, badge("person", "Another name"), " The account is in another name than this vendor. Ask before you save it.") : "", v.account && sure && !same ? el("p", {}, badge("stop", "Another account"), " This is not the saved account. Call the vendor on a number you already know.") : "",
        el("div", {class: "in"}, el("label", {for: "v_photo"}, v.proof_at ? "Use another photo" : "Photo or scan"), photo), mine.length ? el("div", {class: "row"}, pick, el("button", {type: "button", class: "quiet", onclick: guarded(async () => { const s = mine[pick.value]; await send(await (await fetch("/api/samples/" + s.file)).blob(), s.file); })}, "Use sample")) : ""),
      v.proof_state === "reading" ? "" : el("form", {onsubmit: guarded(async () => { await call(path + "/account", {holder: val("a_holder"), account: val("a_account"), ifsc: val("a_ifsc"), size: size.value, agreed_days: val("a_days") ? Number(val("a_days")) : null, how: val("a_how")}); toast("The account is saved"); draw(); })},
        el("h3", {}, v.account ? "Change it" : "Confirm it"), input("a_holder", "Account holder", (sure && p.holder) || (v.account && v.account.holder) || "", {required: true, maxlength: 120}), input("a_account", "Account number", (sure && p.account) || "", {required: true}), input("a_ifsc", "IFSC", (sure && p.ifsc) || "", {required: true, maxlength: 14}),
        el("div", {class: "in"}, el("label", {for: "a_size"}, "Size of the company"), size, el("small", {}, "A micro or small enterprise has to be paid within 15 days, or as agreed, 45 at most")), input("a_days", "Agreed days to pay", v.account && v.account.agreed_days, {type: "number", min: 1, max: 365}), input("a_how", "How did you check it?", "", {required: true, minlength: 3, maxlength: 300, placeholder: "Called them on the number of the contract"}),
        FRONT.who.pays === false ? el("p", {class: "muted"}, "Your account may not confirm bank accounts. Ask root.") : el("button", {}, "Save this account"))));
  const plain = s => s.toLowerCase().replace(/[^a-z0-9]+/g, ""), twin = v.kind === "goods" && vendors.find(x => x.id !== v.id && x.kind === v.kind && plain(x.name) === plain(v.name));
  const steps = bought && bought.rows.length ? el("section", {class: "card"}, el("h2", {}, "Purchases"), reportTable(bought), el("p", {}, el("a", {href: "#/report"}, "Whole report"))) : "";
  main.replaceChildren(el("p", {}, el("a", {href: "#/vendors"}, "All vendors")), el("h1", {}, v.name, " ", el("small", {}, kinds[v.kind])), el("aside", {class: "vside"}, el("div", {}, el("strong", {}, v.gstin || kinds[v.kind]), el("br", {}), [v.contact, v.phone].filter(Boolean).join(", ")), mail ? el("div", {}, el("strong", {}, v.emails.join(", ")), mail) : "", twin ? el("div", {}, badge("person", "Same name, other GSTIN"), " ", el("a", {href: "#/vendors/" + twin.id}, `${twin.name}, ${twin.gstin}`), " is on the list too. Check that both are real.") : "",
    el("details", {}, el("summary", {}, "Change the details, or remove this vendor"), vendorForm(v, kinds, () => { toast("Saved"); draw(); }), el("button", {class: "quiet", onclick: ev => { ev.currentTarget.replaceWith(el("button", {onclick: guarded(async () => { await call(path + "/remove", {}); location.hash = "#/vendors"; })}, `Yes, remove ${v.name}. Its saved account stays`)); }}, "Remove from the list"))), el("div", {}, bank, docs, steps));
  if (v.proof_state === "reading" || papers && papers.documents.some(d => ["waiting", "reading"].includes(d.state))) again();
}
