"use strict";
// The menu: seven groups of pages, one open at a time. It marks the page that is open and shows how much work waits in a group that is closed.

const MENU = {open: "", at: null};  // the open group, and the page for which it was opened

const LEDGER = [  // the pages of the accounts: name, address, what stands on it
  ["General Ledger", "", ["table"]],
  ["Financial Statements", "/profit", ["trial", "profit", "balance", "payables", "receivables", "cash"]],
  ["Bank & Loan Reports", "/loan", ["loan", "working", "stock", "letter"]],
  ["Tax Returns", "/gstr3b", ["gstr3b", "gstr1", "gstr9", "itr4", "gsthistory"]],
  ["Journal Entry", "/enter", ["enter", "upload", "bills"]]];
const LEDGERNAMES = {enter: "Income and expenses", upload: "Upload a table", bills: "What a bill was for", letter: "Letter to the bank"};
const ledgerPage = key => LEDGER.find(x => x[2].includes(key)) || LEDGER[0];

function ledgerTabs(key, s) {  // the statements beside the one that is open
  const may = {enter: true, upload: true, bills: s.units.goods, letter: s.root}, keys = ledgerPage(key)[2].filter(k => k === key || k !== "gsthistory" && (s.reports[k] || may[k]));
  return keys.length < 2 ? "" : el("p", {class: "chips noprint"}, keys.map(k => el("a", {class: "button" + (k === key ? "" : " quiet"), href: "#/accounts/" + k, "aria-current": k === key ? "page" : null}, LEDGERNAMES[k] || s.reports[k].title)));
}

function menuPage() {  // the address in the menu that stands for the open page
  const [, page = "", id = ""] = location.hash.split("/");
  if (["tx", "new"].includes(page)) return "#/";
  if (page === "accounts") return "#/accounts" + ledgerPage(id)[1];
  if (page === "settings") return "#/settings" + (id && id !== "start" ? "/" + id : "");
  if (page === "report") return "#/report" + (id ? "/" + id : "");
  return "#/" + page;
}

function openMenu() {
  const at = menuPage(), groups = [...document.querySelectorAll("#nav .group")], shown = groups.filter(g => [...g.querySelectorAll("a")].some(a => !a.hidden));
  document.querySelectorAll("#nav a").forEach(a => { if (a.getAttribute("href") === at) a.setAttribute("aria-current", "page"); else a.removeAttribute("aria-current"); });
  const now = document.querySelector("#nav a[aria-current]"), mine = now && now.closest(".group");
  const moved = MENU.at !== at;
  if (moved) { MENU.at = at; MENU.open = mine ? mine.id : shown.length === 1 ? shown[0].id : ""; }  // a group that a person opened stays open while the page redraws
  groups.forEach(g => {
    g.hidden = !shown.includes(g);
    g.classList.toggle("on", g.id === MENU.open);
    g.classList.toggle("within", g === mine);
    g.querySelector("button").setAttribute("aria-expanded", String(g.id === MENU.open));
  });
  sums();
  if (moved && now) {  // on a low screen the menu scrolls by itself
    const box = document.querySelector(".menubox > div"), a = now.getBoundingClientRect(), b = box.getBoundingClientRect();
    if (a.bottom > b.bottom) box.scrollTop += a.bottom - b.bottom + 60; else if (a.top < b.top) box.scrollTop -= b.top - a.top + 60;
  }
  if (location.hash !== "#/settings/people") USERS.form = USERS.code = null;  // a code is not left on the page
  document.body.dataset.page = location.hash.slice(2).replace(/\/(new|\d+)$/, "/one").replace("/", "-") || "home";  // every page may have its own look, see pages.css
  document.body.classList.toggle("dash", ["", "#/", "#"].includes(location.hash));
  document.body.classList.toggle("ontrip", location.hash.startsWith("#/tx/"));
  document.body.classList.toggle("onpay", location.hash === "#/payments");
}

const menuName = x => [...x.childNodes].filter(n => n.nodeType === 3).map(n => n.textContent).join("").trim();  // without the sign and the number
function menuFor(may, pages) {  // the menu that somebody else will see, as a list
  const mine = box => [...box.querySelectorAll(":scope > a[data-for]")].filter(a => may(a.dataset.for) && onPages(a.getAttribute("href"), pages)).map(menuName);
  return [...mine(document.getElementById("nav")).map(name => el("li", {}, name)),
    ...[...document.querySelectorAll("#nav .group")].map(g => [menuName(g.querySelector("button")), mine(g.querySelector(".subs"))]).filter(([, subs]) => subs.length).map(([name, subs]) => el("li", {}, name, el("small", {}, subs.join(", "))))];
}

function sums() {  // the work of all pages of a group, on its name
  document.querySelectorAll("#nav .group").forEach(g => { g.querySelector("button .num").textContent = [...g.querySelectorAll("a:not([hidden]) .num")].reduce((n, b) => n + Number(b.textContent), 0) || ""; });
}

function tally(list) {  // purchases that wait for a person, beside the page of their step
  const n = [0, 0, 0, 0];
  for (const t of list) { const w = where(t.links); if (w && ["you", "held"].includes(w.group)) n[w.at]++; }
  ["n_gate", "n_check", "n_books", "n_payments"].forEach((id, k) => { document.getElementById(id).textContent = n[k] || ""; });
  sums();
}

document.querySelectorAll("#nav .group > button").forEach(b => b.addEventListener("click", () => {
  const id = b.parentElement.id;
  MENU.open = MENU.open === id ? "" : id;
  openMenu();
}));
