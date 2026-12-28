"use strict";
// Settings, "Connections & Keys": everything outside G2B that it talks to, on one page. A saved key is shown as dots with its last four characters; a new one takes its place.

const secretField = (id, label, end, hint) => input(id, label, "", {type: "password", autocomplete: "new-password", placeholder: end || "Not set"}, hint || (end ? "Empty: the saved one stays" : ""));

function changeMailbox(s) {  // another password, folder or address for a mailbox that is connected
  const id = k => `${k}_${s.id}`;
  return el("details", {class: "rekey"}, el("summary", {}, "Change"), el("form", {onsubmit: guarded(async () => {
    await call(`inbox/v1/sources/${s.id}/change`, {address: val(id("ma")), host: s.provider === "other" ? val(id("mh")) : "", folder: val(id("mf")), days: Number(val(id("md"))), secret: val(id("ms"))});
    toast("Saved. The mailbox opens with it"); draw();
  })}, input(id("ma"), "Email address", s.address, {type: "email"}), s.provider === "other" ? input(id("mh"), "Address of the mail server", s.host) : "", input(id("mf"), "Folder", s.folder), input(id("md"), "Look back, in days", s.days, {type: "number", min: 1, max: 365}),
    secretField(id("ms"), s.provider === "outlook" ? "Refresh token" : "App password", s.secret_end), el("button", {}, "Test and save")));
}

async function tabKeys() {
  const ask = p => call(p).catch(() => null);
  const [model, src, out, bank, cams, phones, programs] = await Promise.all(["model", "inbox/v1/sources", "passes/v1/account", "payments/v1/bank", "camera/v1/cameras", "phones", "programs"].map(ask));
  const mine = k => ((src && src.sources) || []).filter(s => s.kind === k), link = (to_, text) => el("a", {class: "button quiet", href: "#/settings/" + to_}, text);
  const row = (name, what, key, state, ...more) => el("li", {}, el("div", {class: "what"}, el("strong", {}, name), el("small", {}, what)), el("code", {class: key ? "" : "none"}, key || "No key"), state ? badge("ok", "Connected") : badge("none", "Not set"), el("div", {class: "do"}, more));

  const hosted = model && el("details", {class: "rekey"}, el("summary", {}, "Change"), el("form", {onsubmit: guarded(async () => {
    const want = {mode: "hosted", server: model.server, per_minute: Number(val("k_pace")), key: val("k_model")}, t = await call("model/test", want);
    if (!t.ok) throw new Error(t.said + " Nothing was changed");
    await call("model", want); toast("Saved. The modules start again with it"); setTimeout(draw, 4000);
  })}, secretField("k_model", "Key of the hosted API", model.hosted_end), input("k_pace", "Calls per minute at most", model.per_minute, {type: "number", min: 1, max: 600}), el("button", {}, "Test and save")));
  const where = bank && el("select", {id: "k_where"}, bank.addresses.map(a => el("option", {value: a, selected: a === bank.address}, a)));
  const awx = bank && el("details", {class: "rekey"}, el("summary", {}, "Change"), el("form", {onsubmit: guarded(async () => {
    await call("payments/v1/bank", {client_id: val("k_client"), api_key: val("k_bank"), address: where.value}); toast("Saved. The sandbox accepts these keys"); draw();
  })}, input("k_client", "Client ID", "", {autocomplete: "off", placeholder: bank.client_id || "Not set"}, bank.client_id ? "Empty: the saved one stays" : ""), secretField("k_bank", "API key", bank.api_key), el("div", {class: "in"}, el("label", {for: "k_where"}, "Address"), where, el("small", {}, "Test systems only. The address for real money is refused.")),
    el("div", {class: "row"}, el("button", {}, "Test and save"), bank.kept === "here" ? el("button", {type: "button", class: "quiet", onclick: guarded(async () => { await call("payments/v1/bank/remove", {}); toast("Removed"); draw(); })}, "Remove") : "")));

  return [el("p", {class: "lead"}, "Everything outside G2B that it talks to. A new key is tested first and kept only if it works."),
    el("section", {class: "card"}, el("ul", {class: "connkeys"},
      model ? row("Patram 1.5, hosted API", model.hosted, model.hosted_end, model.hosted_end, model.can_change ? hosted : "") : "",
      model ? row("Patram 1.5, your own server", model.mode === "own" ? model.server : `${model.server} (not in use)`, model.own_end, model.mode === "own", link("model", "AI Model")) : "",
      mine("email").length ? mine("email").map(s => row("Mailbox that brings papers", `${s.address}, folder ${s.folder}. ${s.said || "Not looked at yet"}`, s.secret_end, true, changeMailbox(s))) : row("Mailbox that brings papers", mine("sample").length ? "Only the sample mailbox" : "None", "", false, link("mails", "Connect a mailbox")),
      out ? row("Mail account that sends", out.address ? `${out.address}, ${out.providers[out.provider].label}` : "Mails stay in the outbox", out.secret_end, out.address, link("mails", out.address ? "Change" : "Set it up")) : "",
      mine("drive").length ? mine("drive").map(s => row("Google Drive", s.address, s.secret_end, true, link("sources", "Change"))) : row("Google Drive", "Not signed in", "", false, link("sources", "Sign in")),
      bank ? row("Airwallex, sandbox", bank.ready ? `${bank.address}, client ${bank.client_id}${bank.kept === "at the start" ? ". From the file of the start command" : ""}` : "Payments go to the sandbox bank inside G2B", bank.api_key, bank.ready, awx) : "",
      cams && cams.length ? cams.map(c => row("Gate camera", `${c.name}, ${c.address}`, c.secret_end, true, link("camera", "Change"))) : row("Gate camera", "None. Recordings can be uploaded", "", false, link("camera", "Connect a camera")))),
    el("section", {class: "card"}, el("h2", {}, "Keys that G2B gave out"), el("p", {class: "muted"}, "Each was shown once, to the one who uses it. Here it can be taken back."), el("ul", {class: "connkeys"},
      row("Phones", phones ? phones.phones.map(p => p.name).join(", ") || "None joined" : "", phones && phones.phones.length ? plural(phones.phones.length, ["key", "keys"]) : "", phones && phones.phones.length, link("phones", "Mobile Devices")),
      row("Other programs", programs ? programs.programs.map(p => p.name).join(", ") || "None" : "", programs && programs.programs.length ? plural(programs.programs.length, ["key", "keys"]) : "", programs && programs.programs.length, link("documents", "Document Upload"))))];
}
