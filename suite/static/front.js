"use strict";
// The first page: a truck at the gate whose papers are compared, the login beside it, then the four checks and the app for phones.
// The drawings are in scene.js, the styles and animations in first.css. The comparison is a drawing with invented numbers, not a real check.

const FACTS = [["Truck at the gate", "The number plate, the tax invoice, the e-way bill and the lorry receipt must name the same truck and the same goods.",
    () => el("b", {class: "numberplate"}, "MH 19 DA 2278")],
  ["Invoice check", "The GST numbers, the tax and the sums are worked out again.",
    () => el("dl", {class: "sum"}, [["Goods", "₹1,00,000"], ["GST 18%", "₹18,000"], ["Total", "₹1,18,000"]].map(([k, v]) => el("div", {}, el("dt", {}, k), el("dd", {}, v))))],
  ["Purchase books", "The bill enters the register, with its tax credit.", () => drawing(BOOK)],
  ["Payment", "Only to the account you confirmed, and never twice.", () => [drawing(lampOf("yes", "", "#f7c600", "#10231b")), el("b", {}, "Paid once")]]];

const drawing = svg => { const t = document.createElement("template"); t.innerHTML = svg; return t.content.firstElementChild; };  // only for the drawings written in these files
const ICON = {idle: "M20 20h.01", red: "M12 20h.01M20 20h.01M28 20h.01", yellow: "M18 11a7 7 0 1 0 .01 0M23.5 23.5l5.5 5.5", yes: "M11 21l6 6 12-14", no: "M13 13l14 14M27 13L13 27"};
const lampOf = (icon, label, fill, ink) => `<svg viewBox="0 0 40 40" ${label ? `role="img" aria-label="${label}"` : 'aria-hidden="true"'}><circle cx="20" cy="20" r="20" fill="${fill}"/><path d="${ICON[icon]}" fill="none" stroke="${ink}" stroke-width="4" stroke-linecap="round" stroke-linejoin="round"/></svg>`;
const LOOKS = {idle: ["Not checked yet", "#c9d6cf", "#c9d6cf"], red: ["Waiting", "#d93a20", "#fff"], yellow: ["Reading", "#f7c600", "#10231b"], yes: ["Matches the number plate", "#1f7a55", "#fff"], no: ["Does not match the number plate", "#c92f17", "#fff"]};

const field = (id, label, more) => [el("label", {for: id}, label), el("input", {id, type: "text", required: true, ...more})];

function entry(front) {  // the form on the right: log in, make the first account, or enter the demo
  const go = (path, body) => guarded(async () => {
    try { await call(path, body()); } catch (e) { say.textContent = e.message; return; }
    say.textContent = "";
    await open();
  });
  const code = () => front.code ? field("start", "Start code of this server", {autocomplete: "off", spellcheck: "false", maxlength: 100}) : "", start = () => front.code ? get("start") : "";
  const say = el("p", {class: "wrong", role: "alert"}), get = id => document.getElementById(id).value;
  if (front.first) return el("form", {onsubmit: go("setup", () => ({company: get("company"), name: get("name"), email: get("email"), password: get("password"), start: start()}))},
    el("h2", {}, "Set up your purchase desk"), el("p", {class: "muted"}, "This is the first start. The account is kept on this computer."), code(),
    field("company", "Company", {autocomplete: "organization", maxlength: 80}), field("name", "Your name", {autocomplete: "name", maxlength: 80}), field("email", "Email", {type: "email", autocomplete: "username"}),
    field("password", "Password, at least 10 characters", {type: "password", minlength: 10, autocomplete: "new-password"}), say, el("button", {}, "Create the account"));
  if (JOINING) return el("form", {onsubmit: go("join", () => ({email: get("email"), code: get("code"), password: get("password")}))},
    el("h2", {}, "Your first login"), el("p", {class: "muted"}, "Root of your company gave you a code. It works once."), field("email", "Email", {type: "email", autocomplete: "username"}), field("code", "Code", {autocomplete: "one-time-code", spellcheck: "false", maxlength: 40}),
    field("password", "Your own password, at least 10 characters", {type: "password", minlength: 10, autocomplete: "new-password"}), say, el("button", {}, "Log in"), el("button", {type: "button", class: "plainlink", onclick: () => { JOINING = false; open(); }}, "Back"));
  if (FORGOT) return el("form", {onsubmit: e => e.preventDefault()}, el("h2", {}, "Forgot your password?"),
    el("p", {class: "muted"}, "Ask your supervisor, the person with the root account of your company, for a new code. They make it under User Management. Your old password works until you use the code."),
    el("button", {type: "button", onclick: () => { FORGOT = false; JOINING = true; open(); }}, "I have a code"), el("button", {type: "button", class: "plainlink", onclick: () => { FORGOT = false; open(); }}, "Back"));
  return el("form", {onsubmit: go("login", () => ({email: get("email"), password: get("password")}))},
    el("h2", {}, "Log in"), field("email", "Email", {type: "email", autocomplete: "username"}), field("password", "Password", {type: "password", autocomplete: "current-password"}), say, el("button", {}, "Log in"),
    front.accounts ? [el("button", {type: "button", class: "plainlink", onclick: () => { FORGOT = true; open(); }}, "Forgot password?"),
      el("p", {class: "muted"}, "No account yet? Contact your supervisor: they create your account and give you a code. ", el("button", {type: "button", class: "plainlink inline", onclick: () => { JOINING = true; open(); }}, "I have a code"))] : "",
    front.visit ? el("div", {class: "demo"}, el("button", {type: "button", class: "quiet", onclick: go("demo", () => ({}))}, "Demo only"), el("p", {class: "muted"}, "No account needed. Sample papers and saved answers, apart from the real company.")) : "",
    front.demo ? el("div", {class: "demo"}, el("p", {}, "The demo works with sample papers and saved answers."), code(), el("button", {type: "button", class: "quiet", onclick: go("demo", () => ({start: start()}))}, "Enter the demo"),
      el("p", {}, "It opens as root, who sees everything. Or see what one account below it sees:"), el("p", {class: "chips"}, [["transport", "Truck company"], ["goods", "Distributor"], ["office", "Operations"]].map(([k, t]) => el("button", {type: "button", class: "quiet small", onclick: go("demo", () => ({part: k, start: start()}))}, t)))) : "");
}

// Step 0: the truck arrives. 1 to 9: waiting, reading, result for each paper. 10: the gate is open, or stays shut. 11: the truck drives through, or back. 12: nobody at the gate.
const TIMES = [2600, 900, 1100, 800, 900, 1100, 800, 900, 1100, 800, 4000, 1200, 6000], REST = 10;
const PLATES = ["MH 19 DA 2278", "GJ 05 BX 4417", "KA 51 AC 9036", "TN 44 CD 4807"];  // the next truck is another one
let stopGate = () => {}, JOINING = false, FORGOT = false;

function gateScene(company) {
  const names = ["Tax invoice", "E-way bill", "Lorry receipt"], quiet = matchMedia("(prefers-reduced-motion: reduce)");
  let right = true, step = REST, paused = false, asked = false, clock;
  let turn = 0;
  const svg = drawing(GATE), sign = svg.querySelector(".sign"), plate = svg.querySelector(".plate");
  const cards = names.map(name => ({look: "", lamp: el("span", {class: "lamp"}), tail: el("span", {}), head: el("span", {})}));
  const list = el("ul", {class: "papers"}, cards.map((c, i) => c.box = el("li", {}, el("div", {}, el("span", {class: "paper"}, names[i]), el("b", {}, c.head, c.tail)), c.lamp)));
  const said = el("p", {class: "said", "aria-live": "off"});
  const swap = el("button", {type: "button", onclick: () => { right = !right; asked = true; paused = false; if (quiet.matches) show(); else go(step > REST || step === 0 ? 0 : 7); }});
  const hold = el("button", {type: "button", onclick: () => { paused = !paused; if (paused) clearTimeout(clock); else wait(); show(); }});
  const wait = () => { clearTimeout(clock); clock = setTimeout(() => go((step + 1) % TIMES.length), TIMES[step]); };
  const go = n => { step = n; if (n === 12) turn = (turn + 1) % PLATES.length; show(); wait(); };

  function show() {
    const empty = step === 12, end = step >= REST && !empty, open = end && right, number = PLATES[turn].replace(/ /g, "");
    plate.textContent = PLATES[turn];
    cards.forEach((c, i) => {
      const at = step - 1 - i * 3, wrong = i === 2 && !right, look = step === 0 || empty || at < 0 ? "idle" : at === 0 ? "red" : at === 1 ? "yellow" : wrong ? "no" : "yes";
      c.head.textContent = number.slice(0, 6);
      c.tail.textContent = wrong ? number.slice(6, 8) + number[9] + number[8] : number.slice(6);
      if (c.look === look) return;
      c.look = look; c.box.className = look;
      c.lamp.replaceChildren(drawing(lampOf(look, ...LOOKS[look])));
    });
    said.textContent = empty ? "The papers of the next truck are here before the truck." : step === 0 ? "A truck is coming to the gate." : !end ? `Checking the ${names[Math.floor((step - 1) / 3)].replace(/^[TL]/, x => x.toLowerCase())}.`
      : right ? "The truck at the gate is the truck on the papers." : "The lorry receipt names another truck. The gate stays shut.";
    said.className = "said" + (end ? right ? " yes" : " no" : "");
    said.setAttribute("aria-live", asked && end ? "polite" : "off");
    svg.setAttribute("class", ["gate", open && "open", paused && "paused", !quiet.matches && (step === 0 ? "arrive" : step === 11 ? right ? "leave" : "reverse" : empty ? "empty" : "")].filter(Boolean).join(" "));
    svg.setAttribute("aria-label", empty ? "The gate is shut and no truck is there" : `A goods truck at the gate with the barrier ${open ? "open" : "shut"}`);
    swap.textContent = right ? "Try a wrong lorry receipt" : "Correct the lorry receipt";
    hold.textContent = paused ? "Play" : "Pause"; hold.hidden = quiet.matches;
  }
  const start = () => { clearTimeout(clock); paused = false; if (quiet.matches) { step = REST; show(); } else go(0); };
  const name = text => { const s = (text.trim() || "Your company").slice(0, 34); sign.textContent = s; sign.setAttribute("font-size", Math.min(46, Math.round(700 / s.length))); };
  stopGate();
  stopGate = () => { clearTimeout(clock); quiet.removeEventListener("change", start); stopGate = () => {}; };
  quiet.addEventListener("change", start);
  name(company);
  start();
  return {name, box: el("div", {class: "scene"}, svg, el("div", {class: "compare"}, list, said, el("div", {class: "row"}, swap, hold)))};
}

// The app that is offered: its version is written by mobile/build_apk.py beside the file. The version in the address keeps an old download from being used again.
const appLink = v => "/static/g2b.apk" + (v ? "?v=" + encodeURIComponent(v) : "");
const appFacts = () => fetch("/static/g2b.json", {cache: "no-store"}).then(r => r.ok ? r.json() : {}).catch(() => ({}));

function appOffer() {
  const link = el("a", {class: "button", href: appLink(), download: "g2b.apk"}, "Download the Android app"), about = el("small", {}), what = el("p", {}, "Photograph the three papers or the truck at the gate, and send them here.");
  const box = el("section", {class: "phone"}, el("div", {},
    el("div", {class: "text"}, el("h2", {}, "G2B on your phone"), what, link, about), drawing(PHONE)));
  appFacts().then(a => {
    if (!a.version) return;
    if (navigator.userAgent.includes("G2BApp/" + a.version)) { box.hidden = true; return; }  // this is the app, and it is the newest one
    link.href = appLink(a.version);
    link.download = `g2b-${a.version}.apk`;
    if (a.rings) what.textContent = "Send the papers of a truck as photos instead of an email. The phone rings when the truck may drive, or when a payment waits for your approval.";
    about.textContent = `Version ${a.version}, built ${date(a.built)}, ${Math.round(a.size / 1000)} kB. Android 10 or newer.`;
  });
  return box;
}

function landing(front) {
  const c = front.company || {name: "", about: "", city: "", gstin: "", contact: ""}, scene = gateScene(c.name), form = entry(front);
  if (front.first) form.querySelector("#company").addEventListener("input", ev => scene.name(ev.target.value));
  return el("div", {class: "first"},
    el("div", {class: "top"},
      el("main", {class: "about"},
        el("p", {class: "product"}, el("span", {}, el("strong", {}, "G2B"), " Verify Prior to Pay"), el("a", {href: "#/results"}, "Test results (demo only): see here"), tongue()),
        el("h1", {}, el("span", {}, "Every purchase verified."), " ", el("span", {}, "Every payment justified.")), scene.box),
      el("aside", {class: "entry"}, form)),
    el("section", {class: "checks"},
      el("h2", {}, "Every bill passes four checks before money moves"),
      el("ol", {}, FACTS.map(([a, b, picture], i) => el("li", {}, el("div", {class: "pic" + (i === 3 ? " dark" : "")}, picture()), el("h3", {}, `${i + 1}. ${a}`), el("p", {}, b))))),
    front.app ? appOffer() : "",
    el("footer", {}, el("span", {}, el("b", {}, "G2B"), " Verify Prior to Pay"), [c.name, c.city, c.gstin && "GSTIN " + c.gstin, c.contact].filter(Boolean).map(x => el("span", {}, x)),
      el("span", {}, "Patram 1.5 reads the papers. A program checks every number.")));
}

const onPages = (href, pages) => !pages || pages.includes(href.split("/")[1] || "");  // a role may work on some pages only

async function open() {  // shows the desk if somebody is logged in, else the first page
  const front = await call("front"), box = document.getElementById("front");
  FRONT = front;
  document.body.classList.toggle("closed", !front.who);
  if (!front.who) { clearTimeout(timer); showing++; main.replaceChildren(); if (wantsEvidence()) { await openEvidence(); return; } box.replaceChildren(landing(front)); return; }
  stopGate();
  JOINING = false;
  box.replaceChildren();
  document.querySelectorAll("#nav [data-for]").forEach(a => { a.hidden = !sees(a.dataset.for) || !onPages(a.getAttribute("href"), front.who.pages); });
  document.getElementById("who").replaceChildren(el("strong", {}, front.company ? front.company.name : ""), el("span", {}, front.who.name), front.login ? el("small", {}, front.who.root ? "Root" : front.who.job_name || front.who.parts.map(p => ({transport: "Truck company", goods: "Distributor", office: "Operations"})[p]).join(", ")) : "",
    front.login ? el("button", {class: "quiet", onclick: guarded(async () => { await call("logout", {}); history.replaceState(null, "", "#/"); await open(); })}, "Log out") : "");
  document.getElementById("tongue").replaceChildren(tongue());
  samples = await call("samples").catch(() => []);
  await mode();
  await draw();
}

async function mode() {
  const h = await call("health").catch(() => ({mode: "", today: ""}));
  TODAY = h.today;
  FIXED = TODAY && Math.abs(Date.parse(TODAY) - Date.now()) > 2 * 864e5 ? TODAY : "";  // the day of a sample company stands still
  document.getElementById("mode").textContent = {demo: "Demo: saved answers, no network. Works for the sample papers.", hosted: "Hosted Patram: pictures leave this computer. Use test papers only.", own: "Patram on your own server."}[h.mode] || "";
  if (FIXED) document.getElementById("mode").append(" ", el("span", {}, `In this sample company it is always ${date(FIXED)}.`));
  MODE = h.mode;
  strip();
  return h;
}

document.getElementById("menu").addEventListener("click", ev => {
  const on = document.getElementById("nav").classList.toggle("on");
  ev.currentTarget.setAttribute("aria-expanded", on);
});
window.addEventListener("load", () => open().catch(() => document.getElementById("front").replaceChildren(el("p", {class: "down"}, "The application is not running."))));
