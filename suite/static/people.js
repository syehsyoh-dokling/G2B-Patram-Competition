"use strict";
// Settings, "Users": who works with G2B, what each of them may see, and new accounts. Root sees everything; an account below it sees one or more parts of the company.

const PART_DOES = {transport: "Bills its customers for trips, enters its costs", goods: "Buys, checks and prepares payments, sells goods", office: "Uploads income and expenses, keeps the running costs"};
const USERS = {form: null, code: null};  // the open form: "new" or an email; the code that was just made

async function tabPeople() {
  const {people, parts, jobs} = await call("people"), me = FRONT.who.email;
  const close = () => { USERS.form = null; draw(); }, edit = who => { USERS.form = who; USERS.code = null; draw(); };
  const act = (path, email, after) => guarded(async () => { const r = await call("people/" + path, {email}); if (after) after(r); draw(); });
  const state = p => p.state === "open" ? badge("ok", "Active") : badge("person", p.state === "invited" ? "Code not used yet" : "The code has ended");
  const may = (yes, what) => el("td", {class: "may", "data-what": what}, el("i", {class: yes ? "" : "no", role: "img", "aria-label": `${what}: ${yes ? "yes" : "no"}`}));
  const row = p => el("tr", {}, el("td", {}, el("strong", {}, p.name), p.email === me ? " (you)" : "", el("small", {}, p.email)), el("td", {}, p.root ? "Superadmin (root)" : p.job ? jobs[p.job].name : "Own choice"), Object.keys(parts).map(k => may(p.root || p.parts.includes(k), parts[k])), may(p.root || p.pays && p.parts.includes("goods"), "May release payments"), may(p.root, "Settings and users"), el("td", {}, state(p)),
    el("td", {}, el("div", {class: "row"}, p.email === me ? "" : el("button", {class: "quiet", "aria-label": `Change ${p.name}`, onclick: () => edit(p.email)}, "Change"),
      el("button", {class: "quiet", "aria-label": `New code for ${p.name}`, onclick: act("code", p.email, c => { USERS.code = {email: p.email, ...c}; USERS.form = null; })}, "New code"),
      p.email === me ? "" : el("button", {class: "quiet", "aria-label": `Remove ${p.name}`, onclick: ev => { const b = el("button", {onclick: act("remove", p.email, () => { USERS.form = USERS.code = null; toast(`${p.name} is removed`); })}, "Yes, remove"); ev.currentTarget.replaceWith(b); b.focus(); }}, "Remove"))));
  const who = USERS.form && USERS.form !== "new" ? people.find(p => p.email === USERS.form) : null;
  return [el("div", {class: "head"}, el("div", {}, el("h2", {}, "Users"), el("p", {class: "muted"}, "Root sees all parts of the company together. Every other user sees only what their role needs, or the parts you choose.")), USERS.form === "new" ? "" : el("button", {onclick: () => edit("new")}, "Create user")),
    USERS.code ? codeCard(USERS.code) : "", USERS.form === "new" || who ? userForm(who || {}, people, parts, jobs, close) : "",
    el("section", {class: "card users"}, people.length ? el("table", {}, el("thead", {}, el("tr", {}, [["User"], ["Role"], ...Object.values(parts).map(t => [t, 1]), ["Releases payments", 1], ["Settings", 1], ["State"], [""]].map(([h, mid]) => el("th", {scope: "col", class: mid ? "may" : ""}, h)))), el("tbody", {}, people.map(row)))
      : el("p", {class: "muted"}, "Only the demo account is here. Create a user to see how it works."))];
}

function codeCard({email, code, hours}) {  // shown once: G2B keeps only its hash
  return el("section", {class: "card newcode", role: "status"}, el("h2", {}, "Code for ", email), el("p", {class: "code"}, code),
    el("ol", {}, el("li", {}, "Give this code to the person yourself. G2B sends no mail."), el("li", {}, "On the first page they choose “I have a code” and set their own password.")),
    el("p", {class: "muted"}, `It works once, for ${hours} hours, and is not shown again.`),
    el("div", {class: "row"}, el("button", {class: "quiet", onclick: guarded(async () => { await navigator.clipboard.writeText(code); toast("The code is copied"); })}, "Copy the code"), el("button", {class: "quiet", onclick: () => { USERS.code = null; draw(); }}, "Done")));
}

function userForm(p, people, parts, jobs, close) {  // for a new user, or to change the rights of one
  const is = !!p.email, text = (label, attrs) => { const i = el("input", {type: "text", autocomplete: "off", ...attrs}); return [el("div", {class: "in"}, el("label", {}, label, i)), i]; };
  const [nameBox, name] = text("Name", {value: p.name || "", required: true, maxlength: 80}), [mailBox, mail] = text("Email", {type: "email", value: p.email || "", required: true, maxlength: 200, readonly: is});
  const place = (type, group, title, does, on) => { const i = el("input", {type, name: group, checked: on, onchange: () => follow()}); return [el("label", {class: "place"}, i, el("strong", {}, title), el("small", {}, does)), i]; };
  const job = el("select", {id: "job", onchange: () => follow()}, el("option", {value: ""}, "Own choice of parts"), Object.entries(jobs).map(([k, j]) => el("option", {value: k, selected: k === (is ? p.job : "gate")}, `${j.name}: ${j.does}`)));
  const jobBox = el("div", {class: "in"}, el("label", {for: "job"}, "Role"), job);
  const [someBox] = place("radio", "sees", "A role below root", "Sees and does only what the role needs", !p.root), [rootBox, root] = place("radio", "sees", "Everything (root)", "All parts, the settings and the users", !!p.root);
  const boxes = Object.entries(parts).map(([k, t]) => [k, ...place("checkbox", "part", t, PART_DOES[k], !p.root && (p.parts || []).includes(k))]), [payBox, pays] = place("checkbox", "pays", "May release payments", "Approves and pays. Without it, this user only prepares them", !!p.pays && !p.root);
  const some = el("fieldset", {}, el("legend", {}, "Which parts"), el("div", {class: "choices"}, boxes.map(b => b[1]))), money = el("fieldset", {}, el("legend", {}, "Payments"), el("div", {class: "choices"}, payBox));
  const menu = el("ul", {}), note = el("p", {}), wrong = el("p", {class: "wrongs", role: "alert"}), chosen = () => boxes.filter(b => b[2].checked).map(b => b[0]);
  const follow = () => {  // the same rule as the menu itself, see sees() in app.js
    const j = !root.checked && jobs[job.value], mine = j ? j.parts : chosen(), all = root.checked, may = w => all || w === "any" || (w === "sells" ? mine.some(k => k !== "office") : mine.includes(w)), none = !all && !mine.length;
    jobBox.hidden = all; some.hidden = all || !!j; money.hidden = all || !!j || !mine.includes("goods");
    menu.replaceChildren(...(none ? [] : menuFor(may, j && j.pages)));
    note.textContent = j ? j.does + "." : none ? "Tick at least one part." : all || mine.includes("goods") && pays.checked ? "May release payments." : mine.includes("goods") ? "Prepares payments; somebody else releases them." : "Has no part in payments.";
  };
  const form = el("form", {class: "card", onsubmit: guarded(async () => {
    const email = mail.value.trim().toLowerCase(), mine = chosen();
    wrong.textContent = !is && people.some(x => x.email === email) ? "There is a user with this email already. Change that one in the list." : !root.checked && !job.value && !mine.length ? "Tick at least one part of the company, or choose Everything." : "";
    if (wrong.textContent) return;
    try {
      const r = await call("people", {email, name: name.value.trim(), root: root.checked, job: root.checked ? "" : job.value, parts: root.checked ? [] : mine, pays: !root.checked && mine.includes("goods") && pays.checked});
      USERS.form = null; USERS.code = r.code ? {email, ...r} : null;
      if (!r.code) toast("Saved. It counts at once");
    } catch (e) { wrong.textContent = e.message; return; }
    draw();
  })}, el("h2", {}, is ? `Change ${p.name}` : "Create user"), el("div", {class: "userform"},
    el("div", {}, el("div", {class: "grid2"}, nameBox, mailBox), el("fieldset", {}, el("legend", {}, "What may this user see?"), el("div", {class: "choices"}, someBox, rootBox)), jobBox, some, money, wrong,
      el("div", {class: "row"}, el("button", {}, is ? "Save" : "Create user"), el("button", {type: "button", class: "quiet", onclick: close}, "Cancel"))),
    el("aside", {class: "preview", "aria-live": "polite"}, el("h3", {}, "This user's menu"), menu, note)));
  follow();
  return form;
}
