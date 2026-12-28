"use strict";
// Plain JavaScript, no libraries. Text from bills is only ever set as text, never as HTML.
const $ = id => document.getElementById(id);
const TOP = ["supplier_name", "supplier_gstin", "buyer_gstin", "invoice_number", "invoice_date", "place_of_supply"];
const AMOUNTS = ["taxable_value", "cgst", "sgst", "igst", "round_off", "grand_total"];
const inside = window.top !== window;  // shown inside the application (suite/): no second title, and the register first
const linked = () => Number((location.hash.match(/^#bill-(\d+)$/) || [])[1]) || null;
let TEXT, lang = localStorage.getItem("lang") || "en", state, open = linked(), tab = inside && !open ? "books" : "bills", timer, large = false;
document.documentElement.classList.toggle("inside", inside);

const t = (k, v = {}) => TEXT[lang].ui[k].replace(/\{(\w+)\}/g, (_, n) => v[n]);
const monthName = m => /^\d{4}-\d\d$/.test(m) ? new Date(m + "-01T00:00").toLocaleDateString(lang === "hi" ? "hi-IN" : "en-GB", {month: "long", year: "numeric"}) : m;
const money = x => x == null ? "–" : "₹" + Number(x).toLocaleString("en-IN", {minimumFractionDigits: 2, maximumFractionDigits: 2});

function el(tag, attrs = {}, ...kids) {
  const e = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs)) {
    if (k.startsWith("on")) e.addEventListener(k.slice(2), v);
    else if (k === "style") e.style.cssText = v;  // the security policy of the page blocks style as an attribute
    else if (v === true) e.setAttribute(k, "");
    else if (v !== false && v != null) e.setAttribute(k, v);
  }
  e.append(...kids.flat().filter(x => x != null && x !== false));
  return e;
}

async function api(path, body) {
  const o = body === undefined ? {} : {method: "POST", headers: {"X-Bills": "1"}};
  if (body instanceof FormData) o.body = body;
  else if (body !== undefined) { o.body = JSON.stringify(body); o.headers["Content-Type"] = "application/json"; }
  const r = await fetch("api/" + path, o);
  const data = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error(typeof data.detail === "string" ? data.detail : "error");
  return data;
}
const message = e => TEXT[lang].error[e.message] || t("error");
function toast(s) { $("toast").textContent = s; clearTimeout(toast.t); toast.t = setTimeout(() => $("toast").textContent = "", 5000); }
const act = f => async (...a) => { try { await f(...a); } catch (e) { toast(message(e)); } };

function frame() {
  document.documentElement.lang = lang;
  document.title = $("title").textContent = t(inside ? "tab_books" : "title");
  $("language").textContent = t("other_language");
  $("mode").textContent = t("mode_" + state.mode, {server: state.server, today: state.today});
  $("mode").className = state.mode === "hosted" ? "sends" : "";
  $("tabs").replaceChildren(...["bills", "books", "settings"].map(x =>
    el("button", {"aria-current": tab === x ? "page" : null, onclick: () => { tab = x; open = null; draw(); }}, t("tab_" + x))));
}

const draw = act(async () => {
  clearTimeout(timer);
  state = await api("state");
  frame();
  if (tab === "books") return drawBooks();
  if (tab === "settings") return drawSettings();
  return open === null ? drawList() : drawBill();
});

// ---- list ----
const needs = b => b.state === "review";
const name = b => (b.values && b.values.supplier_name) || b.name;

function item(b) {
  let tag;
  if (b.state === "failed") tag = el("span", {class: "tag bad"}, t("list_failed"));
  else if (b.state === "queued" || b.state === "reading") tag = el("span", {class: "tag"}, t(b.state));
  else if (b.duplicate) tag = el("span", {class: "tag bad"}, "2×");
  else if (b.doubt.length) tag = el("span", {class: "tag doubt"}, t("to_check", {n: b.doubt.length}));
  else if (b.itc === "blocked") tag = el("span", {class: "tag bad"}, t("itc_blocked", {tax: money(b.tax)}));
  else tag = el("span", {class: "tag good"}, "✓");
  const v = b.values || {};
  const sub = [t("bill") + " " + b.id, v.invoice_number, v.invoice_date, v.grand_total != null && money(v.grand_total)].filter(Boolean).join(" · ");
  return el("li", {}, el("button", {onclick: () => { open = b.id; draw(); }}, el("img", {src: `api/bills/${b.id}/image`, alt: "", loading: "lazy"}), el("span", {class: "who"}, name(b), el("small", {}, sub)), tag));
}

function drawList() {
  const bills = state.bills, busy = bills.filter(b => b.state === "queued" || b.state === "reading");
  const input = el("input", {type: "file", accept: "image/*", multiple: true, onchange: act(async e => {
    const form = new FormData();
    for (const f of e.target.files) form.append("files", f);
    if (![...form.keys()].length) return;
    const r = await api("bills", form);
    if (r.bad.length) toast(r.bad.map(x => x.name + " " + (TEXT[lang].error[x.error] || "")).join(", "));
    draw();
  })});
  const out = [el("div", {class: "card"}, el("div", {class: "row"},
    el("label", {class: "button add"}, input, t("add")),
    state.mode === "demo" && state.demo_bills > 0 && !bills.length && el("button", {class: "quiet", onclick: act(async () => { await api("demo", {}); draw(); })}, t("load_demo", {n: state.demo_bills}))),
    el("p", {class: "soft"}, t("add_hint")))];
  if (busy.length) out.push(el("div", {class: "card"}, el("div", {}, t("progress", {done: bills.length - busy.length, all: bills.length})),
    el("progress", {max: bills.length, value: bills.length - busy.length})));
  if (!bills.length) out.push(el("p", {class: "soft"}, t("none_yet")));
  const part = (k, list) => list.length && out.push(el("h2", {}, `${t(k)} (${list.length})`), el("ul", {class: "list"}, list.map(item)));
  const mine = bills.filter(needs);
  if (bills.length && !busy.length && !mine.length) out.push(el("p", {class: "note good"}, t("all_clear")));
  part("list_doubt", mine);
  part("list_failed", bills.filter(b => b.state === "failed"));
  part("list_working", busy);
  part("list_done", bills.filter(b => b.state === "done"));
  $("main").replaceChildren(...out);
  if (busy.length) timer = setTimeout(draw, 1500);
}

// ---- one bill ----
function show(f) {  // bring the part of the picture into view where this field is usually printed
  const p = document.querySelector(".picture");
  if (!p) return;
  large = p.querySelector("img").naturalWidth > 800;  // a narrow receipt is large enough already
  p.classList.toggle("large", large);
  const go = () => {
    const h = p.scrollHeight, name = f === "supplier_name" || f === "supplier_gstin";
    p.scrollTo({top: TOP.includes(f) ? 0 : h * 0.22, left: name || f === "buyer_gstin" ? 0 : p.scrollWidth, behavior: "smooth"});
  };
  requestAnimationFrame(go);
}

const shown = (f, v) => v == null ? "" : AMOUNTS.includes(f) ? Number(v).toFixed(2) : String(v);

function fieldCard(b, f) {
  const x = b.fields[f], label = TEXT[lang].field[f], was = shown(f, x.value);
  const input = el("input", {id: "f_" + f, value: was, autocomplete: "off", spellcheck: "false", class: f.endsWith("gstin") || f === "invoice_number" ? "code" : null,
    inputmode: AMOUNTS.includes(f) && f !== "round_off" ? "decimal" : null, onfocus: () => show(f),
    oninput: () => save.textContent = input.value === was && was ? t("confirm") : t("save"),
    onkeydown: e => { if (e.key === "Enter") save.click(); }});
  const err = el("div", {class: "error", role: "alert"});
  const send = async value => {
    try {
      const r = await api(`bills/${b.id}/field`, {field: f, value});
      if (r.fields[f].status === "check") toast(TEXT[lang].why[r.fields[f].why]);
      await draw();
    } catch (e) { err.textContent = message(e); }
  };
  const save = el("button", {onclick: () => send(input.value)}, was ? t("confirm") : t("save"));
  const other = x.other != null && el("button", {class: "quiet", onclick: () => { input.value = shown(f, x.other); input.dispatchEvent(new Event("input")); }}, t("also_seen") + " " + shown(f, x.other));
  const none = f.endsWith("gstin") && el("button", {class: "quiet", onclick: () => send("")}, t("none_on_bill"));
  return el("div", {class: "card field"}, el("label", {for: "f_" + f}, label),
    x.why && x.status !== "ok" && el("p", {class: "why"}, TEXT[lang].why[x.why]), input, err, el("div", {class: "row"}, save, other, none));
}

function itemsCard(b) {
  const row = (a, r) => el("tr", {}, el("td", {}, el("input", {value: a ?? "", inputmode: "decimal", "aria-label": t("amount")})), el("td", {}, el("input", {value: r ?? "", inputmode: "decimal", "aria-label": t("rate")})));
  const body = el("tbody", {}, b.items.map(([a, r]) => row(a, r)));
  return el("div", {class: "card"}, el("strong", {}, t("split_edit")), el("p", {class: "soft"}, t("split_help")),
    el("div", {class: "scroll"}, el("table", {}, el("thead", {}, el("tr", {}, el("th", {}, t("amount")), el("th", {}, t("rate")))), body)),
    el("div", {class: "row"}, el("button", {class: "quiet", onclick: () => body.append(row())}, t("add_row")),
      el("button", {onclick: act(async () => {
        const num = i => i.value.trim() === "" ? NaN : Number(i.value.replaceAll(",", ""));
        const rows = [...body.rows].map(r => [...r.querySelectorAll("input")]).filter(([a, r]) => a.value.trim() || r.value.trim()).map(r => r.map(num));
        if (rows.flat().some(Number.isNaN)) throw new Error("bad_value");
        await api(`bills/${b.id}/items`, {items: rows});
        draw();
      })}, t("save"))));
}

async function drawBill() {
  const b = await api("bills/" + open);
  const rest = state.bills.filter(x => needs(x) && x.id !== b.id), next = rest.find(x => x.id > b.id) || rest[0];
  const side = [];
  const bar = el("div", {class: "row"}, el("button", {class: "quiet", onclick: () => { open = null; draw(); }}, t("back")),
    next && el("button", {class: b.state === "done" ? null : "quiet", onclick: () => { open = next.id; draw(); }}, t("next")));
  if (!b.fields) {
    side.push(el("div", {class: "note bad"}, TEXT[lang].error[b.error] || t(b.state === "reading" ? "reading" : "queued"),
      b.state === "failed" && el("div", {class: "row"}, el("button", {onclick: act(async () => { await api(`bills/${b.id}/retry`, {}); draw(); })}, t("retry")))));
    if (b.state !== "failed") timer = setTimeout(draw, 1500);
  } else {
    if (b.state === "done") side.push(el("div", {class: "note good"}, t("in_books")));
    if (b.duplicate) side.push(el("div", {class: "note bad"}, t(b.duplicate.kind === "maybe" ? "dup_maybe" : "dup_sure", {n: b.duplicate.of}),
      el("div", {class: "row"}, [true, false].map(keep => el("button", {class: keep ? "quiet" : null, onclick: act(async () => {
        await api(`bills/${b.id}/duplicate`, {keep});
        if (!keep) open = null;
        draw();
      })}, t(keep ? "dup_keep" : "dup_remove"))).reverse())));
    if (b.doubt.length) side.push(el("h2", {}, t("check_these", {n: b.doubt.length})), ...b.doubt.map(f => fieldCard(b, f)));
    const itemTrouble = b.warnings.some(w => ["items_sum", "items_missing", "tax_amount", "rate_unknown", "rate_illegal"].includes(w));
    if (itemTrouble && b.state === "review") side.push(itemsCard(b));
    const reasons = [...new Set([...b.itc_why, ...b.warnings])].map(c => el("li", {}, TEXT[lang].why[c]));
    if (!b.doubt.length || b.itc === "blocked") side.push(el("div", {class: "note " + (b.itc === "blocked" ? "bad" : reasons.length ? "doubt" : "good")},
      el("strong", {}, t("itc") + ": "), t("itc_" + b.itc, {tax: money(b.tax)}), reasons.length > 0 && el("ul", {}, reasons)));
    if (b.itc === "blocked" && !b.doubt.length) {
      const out = el("div", {"aria-live": "polite"});
      side.push(el("div", {class: "card"}, el("button", {class: "quiet", onclick: act(async () => {
        const n = await api(`bills/${b.id}/note`, {});
        const text = el("textarea", {rows: "6", "aria-label": t("note_" + n.to)}); text.value = n.text;
        out.replaceChildren(el("p", {}, el("strong", {}, t("note_" + n.to))), text, el("p", {class: "soft"}, t(n.by === "patram" ? "by_patram" : "by_engine") + " " + t("not_sent")));
      })}, t("write_note")), out));
    }
    if (b.state === "review" && !b.doubt.length && !b.duplicate) side.push(el("p", {}, el("button", {onclick: act(async () => { await api(`bills/${b.id}/done`, {}); draw(); })}, t(b.itc === "blocked" ? "done_hold" : "done_plain"))));
    const fine = [...TOP, ...AMOUNTS].filter(f => !b.doubt.includes(f));
    side.push(el("details", {class: "card", open: !b.doubt.length}, el("summary", {}, t("fine", {n: fine.length})), el("dl", {}, fine.map(f => {
      const line = el("div", {}, el("div", {}, el("dt", {}, TEXT[lang].field[f]), el("dd", {}, AMOUNTS.includes(f) ? money(b.values[f]) : b.values[f] ?? t("not_printed"))),
        (!b.open || b.open.includes(f)) && el("button", {class: "quiet", onclick: () => { const c = fieldCard(b, f); line.replaceWith(c); c.querySelector("input").focus(); }}, t("change")));
      return line;
    }))));
    if (b.split) side.push(el("div", {class: "card"}, el("strong", {}, t("split")), el("div", {class: "scroll"}, el("table", {}, el("tbody", {}, b.split.map(s =>
      el("tr", {}, el("td", {}, s.rate + "%"), el("td", {class: "n"}, money(s.taxable)), el("td", {class: "n"}, money(s.tax)))))))));
  }
  side.push(el("p", {}, el("button", {class: "quiet", onclick: act(async () => { if (confirm(t("remove_sure"))) { await api(`bills/${b.id}/remove`, {}); open = null; draw(); } })}, t("remove"))));
  const pic = el("div", {class: "picture" + (large ? " large" : ""), tabindex: "0"}, el("img", {src: `api/bills/${b.id}/image`, alt: name(b)}));
  $("main").replaceChildren(bar, el("div", {class: "review"},
    el("div", {class: "side"}, pic, el("button", {class: "quiet", onclick: () => { large = !large; pic.classList.toggle("large", large); }}, t("zoom"))),
    el("div", {}, side)));
  if (b.doubt && b.doubt.length) pic.querySelector("img").addEventListener("load", () => show(b.doubt[0]), {once: true});
}

// ---- register ----
async function drawBooks() {
  const r = await api("register"), out = [], margin = [];
  if (r.rows.length) {
    const q = el("input", {id: "ask", maxlength: "300", placeholder: t("ask_hint"), autocomplete: "off"}), box = el("div", {"aria-live": "polite"});
    const ask = act(async () => {
      if (!q.value.trim()) return q.focus();
      box.replaceChildren(el("p", {class: "soft"}, t("asking")));
      let a;
      try { a = await api("ask", {question: q.value}); } catch (e) { box.replaceChildren(); throw e; }
      box.replaceChildren(el("p", {}, el("strong", {}, a.text)), a.found && el("details", {}, el("summary", {}, t("how")), el("ul", {}, a.steps.map(s => el("li", {}, s))),
        el("p", {class: "soft"}, t(a.by === "patram" ? "by_patram" : "by_engine"))));
    });
    q.addEventListener("keydown", e => { if (e.key === "Enter") ask(e); });
    const examples = (await api("examples")).filter(x => /[\u0900-\u097f]/.test(x) === (lang === "hi"));
    margin.push(el("div", {class: "card field"}, el("label", {for: "ask"}, t("ask")), q, el("div", {class: "row"}, el("button", {onclick: ask}, t("ask_button"))),
      el("div", {class: "tries"}, examples.map(x => el("button", {class: "quiet", onclick: e => { q.value = x; ask(e); }}, x))), box));
  }
  if (r.waiting) out.push(el("p", {class: "note doubt"}, t("waiting", {n: r.waiting})));
  if (!r.rows.length) out.push(el("p", {class: "soft"}, t("books_empty")));
  else {
    const cols = ["taxable", "cgst", "sgst", "igst", "claim", "hold"], sum = Object.fromEntries(cols.map(c => [c, r.groups.reduce((a, g) => a + g[c], 0)]));
    const head = c => ["cgst", "sgst", "igst"].includes(c) ? c.toUpperCase() : t(c);
    const pct = x => x == null ? "?" : x + "%";
    margin.push(el("div", {class: "card files"}, [["csv", "register.csv"], ["tally1", "tally-ledgers.xml"], ["tally2", "tally-vouchers.xml"]].map(([k, f]) => el("a", {class: "button quiet", href: "export/" + f}, t(k))), el("p", {class: "soft"}, t("books_hint"))));
    const all = sum.claim + sum.hold, bill = x => el("button", {class: "link", onclick: () => { open = x.id; tab = "bills"; draw(); }}, x.number || t("open"));
    let month = "";
    const under = x => { if (x.month === month) return null; month = x.month; const g = r.groups.filter(y => y.month === month), add = c => g.reduce((a, y) => a + y[c], 0); return el("tr", {class: "month"}, el("td", {colspan: "4"}, monthName(month)), ["taxable", "cgst", "sgst", "igst"].map(c => el("td", {class: "n"}, money(add(c)))), el("td", {})); };
    out.push(el("div", {class: "sums"}, [["claim", sum.claim], ["hold", sum.hold], ["taxable", sum.taxable]].map(([k, n]) => el("div", {class: k}, el("span", {}, t(k)), el("strong", {}, money(n)))),
        all > 0 && el("div", {class: "share", "aria-hidden": "true"}, el("i", {style: `width:${100 * sum.claim / all}%`}))),
      el("h2", {}, `${t("month")} × ${t("rate")}`),
      el("div", {class: "scroll"}, el("table", {}, el("thead", {}, el("tr", {}, el("th", {}, t("month")), el("th", {class: "n"}, t("rate")), cols.map(c => el("th", {class: "n"}, head(c))))),
        el("tbody", {}, r.groups.map(g => el("tr", {}, el("td", {}, monthName(g.month)), el("td", {class: "n"}, pct(g.rate)), cols.map(c => el("td", {class: "n"}, money(g[c])))))),
        el("tfoot", {}, el("tr", {}, el("td", {colspan: "2"}, t("total")), cols.map(c => el("td", {class: "n"}, money(sum[c]))))))),
      el("h2", {}, t("tab_bills")),
      el("div", {class: "scroll"}, el("table", {}, el("thead", {}, el("tr", {}, ["date", "supplier", "number", "rate", "taxable", "cgst", "sgst", "igst", "itc"].map((c, i) => el("th", {class: i > 2 && i < 8 ? "n" : null}, head(c))))),
        el("tbody", {}, r.rows.flatMap(x => [under(x), el("tr", {}, el("td", {}, x.date), el("td", {}, x.supplier || "", el("small", {class: "soft"}, x.gstin || "")), el("td", {}, bill(x)), el("td", {class: "n"}, pct(x.rate)),
          ["taxable", "cgst", "sgst", "igst"].map(c => el("td", {class: "n"}, money(x[c]))),
          el("td", {}, x.itc === "claim" ? el("span", {class: "tag good"}, "✓") : x.itc === "none" ? "–" : el("span", {class: "tag bad", title: x.why.map(c => TEXT[lang].why[c]).join(" ")}, t("hold"))))].filter(Boolean))))));
  }
  const at = out.findIndex(x => x.tagName === "H2" && x.textContent === t("tab_bills"));  // the bills one by one need the whole width
  $("main").replaceChildren(margin.length ? el("div", {class: "register"}, el("div", {class: "book"}, out.slice(0, at)), el("aside", {}, margin), el("div", {class: "book whole"}, out.slice(at))) : el("div", {}, out));
}

function drawSettings() {
  const input = el("input", {id: "own", class: "code", value: state.own_gstin, autocomplete: "off", spellcheck: "false"}), err = el("div", {class: "error", role: "alert"});
  $("main").replaceChildren(el("div", {class: "card field"}, el("label", {for: "own"}, t("own_gstin")), el("p", {class: "soft"}, t("own_help")), input, err,
    el("div", {class: "row"}, el("button", {onclick: async () => {
      err.textContent = "";
      try { await api("settings", {own_gstin: input.value}); toast(t("saved")); } catch (e) { err.textContent = message(e); }
    }}, t("save")))));
}

$("language").addEventListener("click", () => { lang = lang === "en" ? "hi" : "en"; localStorage.setItem("lang", lang); draw(); });
window.addEventListener("hashchange", () => { if (linked()) { open = linked(); tab = "bills"; draw(); } });
fetch("static/text.json").then(r => r.json()).then(x => { TEXT = x; draw(); });
