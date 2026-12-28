"use strict";
// Accuracy Results, first part: Patram alone beside Patram with G2B. The data is static/simulations.json, made by suite/make_results.py from the saved answers.

const WAYS3 = [["alone", "Patram alone", "Three full pages and all rules in one question"], ["playground", "Our workflow in the Playground", "The same Patram, with our rules around it"], ["g2b", "G2B", "The same PDF files, sent to this application"]];
const VERDICT = {GO: "may leave", HOLD: "stopped", PERSON: "to a person"};
const SQUARE = {right: ["Right", ""], other: ["Stopped, but for another reason", "M3.5 7h7"], stopped: ["In order, but stopped", "M7 3v5M7 10.5h.01"], gone: ["Problem let go", "M4 4l6 6M10 4l-6 6"], none: ["Not run", ""]};
const stateOf = (t, way) => !t[way] ? "none" : t[way] === t.expected ? "right" : t.expected === "GO" ? "stopped" : t[way] === "GO" ? "gone" : "other";
const SIM = {set: "", pick: null, data: null};
const tidyName = s => { const x = s.replaceAll("_", " ").replaceAll("+", " and "); return x[0].toUpperCase() + x.slice(1); };
const percent = (k, n) => Math.round(1000 * k / n) / 10;

async function simulations() {
  SIM.data = SIM.data || await fetch("/static/simulations.json").then(r => { if (!r.ok) throw new Error("The results are not there"); return r.json(); });
  return SIM.data;
}

function countOf(list, way) {
  const mine = list.filter(t => t[way]), n = s => mine.filter(t => stateOf(t, way) === s).length, bad = mine.filter(t => t.expected !== "GO").length;
  return {n: mine.length, right: n("right"), gone: n("gone"), stopped: n("stopped"), bad, good: mine.length - bad};
}

// ---------- one square for each truck ----------
function squares(list, way, choose) {
  const PER = 15, S = 17, group = (items, title) => {
    const rows = Math.ceil(items.length / PER);
    if (!rows) return "";
    const NS = "http://www.w3.org/2000/svg", svg = document.createElementNS(NS, "svg");
    svg.setAttribute("viewBox", `0 0 ${PER * S} ${rows * S}`);
    svg.setAttribute("role", "img");
    svg.setAttribute("aria-label", `${title}: ` + Object.entries(SQUARE).map(([s, [text]]) => [items.filter(t => stateOf(t, way) === s).length, text]).filter(([k]) => k).map(([k, text]) => `${k} ${text.toLowerCase()}`).join(", "));
    items.forEach((t, i) => {
      const g = document.createElementNS(NS, "g"), s = stateOf(t, way), r = document.createElementNS(NS, "rect"), tip = document.createElementNS(NS, "title");
      g.setAttribute("class", `sq ${s}${SIM.pick === t.id ? " on" : ""}`);
      g.setAttribute("transform", `translate(${i % PER * S + 1.5} ${Math.floor(i / PER) * S + 1.5})`);
      for (const [k, v] of Object.entries({width: 14, height: 14, rx: 3})) r.setAttribute(k, v);
      tip.textContent = `${t.id}, ${tidyName(t.what)}: ${SQUARE[s][0]}`;
      g.append(tip, r);
      if (SQUARE[s][1]) { const p = document.createElementNS(NS, "path"); p.setAttribute("d", SQUARE[s][1]); g.append(p); }
      g.addEventListener("click", () => choose(t.id));
      svg.append(g);
    });
    return el("div", {class: "squares"}, el("small", {}, `${title}: ${items.length}`), svg);
  };
  return [group(list.filter(t => t.expected !== "GO"), "Must be stopped"), group(list.filter(t => t.expected === "GO"), "In order, may leave")];
}

function oneTruck(t) {
  const names = ["Invoice", "E-way bill", "Lorry receipt"];
  return el("section", {class: "onetruck", "aria-live": "polite"}, el("h3", {}, `${t.id}: ${tidyName(t.what)}`), el("p", {}, `Written down before the test: ${VERDICT[t.expected]}.`),
    el("dl", {}, WAYS3.map(([k, name]) => { const s = stateOf(t, k); return el("div", {class: s}, el("dt", {}, name), el("dd", {}, t[k] ? `${tidyName(VERDICT[t[k]])}. ${s === "right" ? "Right" : SQUARE[s][0]}` : "Not run yet")); })),
    t.g2b !== "GO" && t.why.length ? el("p", {class: "muted"}, `What G2B said: ${t.why.slice(0, 3).join("; ")}`) : "",
    el("div", {class: "papers3"}, t.pages.map((name, i) => el("a", {href: `/api/simulations/${t.id}/${i + 1}`, target: "_blank", rel: "noopener"}, el("img", {src: `/api/simulations/${t.id}/${i + 1}`, alt: `Page ${i + 1} of ${t.id}`, loading: "lazy"}), el("small", {}, t.set === "gaps" ? `Page ${i + 1}` : names[i])))));
}

function truckBoard(x) {
  const box = el("section", {class: "sim board"});
  const show = () => {
    const list = x.trucks.filter(t => !SIM.set || t.set === SIM.set), both = list.filter(t => t.playground && t.g2b), same = both.filter(t => t.playground === t.g2b).length;
    const free = both.filter(t => (t.playground === "GO") === (t.g2b === "GO")).length;
    const choose = id => { SIM.pick = SIM.pick === id ? null : id; show(); }, pick = list.find(t => t.id === SIM.pick);
    const select = (label, value, options, change) => el("label", {}, label, el("select", {onchange: ev => { change(ev.target.value); show(); }}, options.map(([v, text]) => el("option", {value: v, selected: v === value}, text))));
    box.replaceChildren(el("h2", {}, "The trucks of the Playground, sent to G2B"),
      el("p", {class: "lead"}, `${x.trucks.length} trucks with their three papers. One square is one truck; choose one to see its papers and the three answers.`),
      el("div", {class: "pickers"}, select("Trucks", SIM.set, [["", "All sets"], ...Object.entries(x.sets).map(([k, about]) => [k, `${k}: ${about}`])], v => { SIM.set = v; SIM.pick = null; }),
        select("One truck", SIM.pick || "", [["", "Choose"], ...list.map(t => [t.id, `${t.id}, ${tidyName(t.what)}`])], v => { SIM.pick = v || null; })),
      el("ul", {class: "key"}, Object.entries(SQUARE).filter(([s]) => WAYS3.some(([k]) => list.some(t => stateOf(t, k) === s))).map(([s, [text, d]]) => el("li", {}, drawing(`<svg viewBox="0 0 14 14" class="sq ${s}" aria-hidden="true"><rect x=".5" y=".5" width="13" height="13" rx="3"/>${d ? `<path d="${d}"/>` : ""}</svg>`), text))),
      el("div", {class: "three"}, WAYS3.map(([k, name, about]) => { const c = countOf(list, k); return el("div", {}, el("h3", {}, name), el("p", {class: "muted"}, about),
        el("p", {class: "sum"}, c.n ? [el("b", {}, `${c.right} of ${c.n}`), " right"] : "Not run yet"), c.n ? el("p", {}, `${c.gone} of ${c.bad} problem trucks let go, ${c.stopped} of ${c.good} good ones stopped`) : "", squares(list, k, choose)); })),
      both.length ? el("p", {class: "same"}, el("b", {}, `${same} of ${both.length}`), ` trucks that ran in both got the same answer in the Playground and in G2B. May the truck leave or not: the same for ${free}.`) : "",
      pick ? oneTruck(pick) : "",
      el("p", {class: "muted"}, "Drawn papers. Most of these trucks were seen while the program was built, so this shows the same treatment, not a fresh accuracy. Fresh sets are on the page Patram alone or with G2B."));
  };
  show();
  return box;
}

// ---------- two dots on one line for each test ----------
function dots(title, lead, rows, less) {
  return el("section", {class: "sim"}, el("h2", {}, title), el("p", {class: "lead"}, lead),
    el("ul", {class: "key"}, el("li", {}, el("i", {class: "dot alone"}), "Patram alone"), el("li", {}, el("i", {class: "dot g2b"}), "Patram with G2B")),
    el("div", {class: "dots", role: "table", "aria-label": title},
      el("div", {class: "dotrow head", role: "row"}, el("span", {role: "columnheader"}, "Test"), el("span", {class: "axis", role: "columnheader", "aria-label": "Share of cases"}, ["0%", "50%", "100%"].map(t => el("i", {}, t))), el("span", {role: "columnheader"}, "Alone"), el("span", {role: "columnheader"}, "With G2B")),
      rows.map(r => { const a = percent(r.alone, r.n), b = percent(r.g2b, r.n), better = less ? b <= a : b >= a; return el("div", {class: "dotrow", role: "row", tabindex: "0"},
        el("span", {role: "cell"}, el("strong", {}, r.name), el("small", {}, `${r.group}, ${r.n.toLocaleString("en-IN")} cases`)),
        el("span", {class: "line", role: "cell", "aria-hidden": "true"}, el("i", {class: "bar" + (better ? "" : " worse"), style: `left:${Math.min(a, b)}%;width:${Math.abs(a - b)}%`}), el("i", {class: "dot alone", style: `left:${a}%`}), el("i", {class: "dot g2b", style: `left:${b}%`})),
        el("span", {class: "num", role: "cell"}, `${r.alone}`, el("small", {}, `${a}%`)), el("span", {class: "num g", role: "cell"}, `${r.g2b}`, el("small", {}, `${b}%`)),
        el("span", {class: "tip", role: "tooltip"}, el("b", {}, `${r.alone} and ${r.g2b} of ${r.n.toLocaleString("en-IN")}`), r.note ? el("span", {}, r.note) : "", el("code", {}, r.run))); })));
}

function onlyG2B(rows) {
  return el("section", {class: "sim"}, el("h2", {}, "Tests of G2B alone"), el("p", {class: "lead"}, "Patram alone was not asked here: it cannot photograph a truck or pay a bill, or nobody measured it."),
    el("ul", {class: "bars"}, rows.map(r => el("li", {}, el("span", {}, el("strong", {}, r.name), el("small", {}, r.note)), el("span", {class: "meter", "aria-hidden": "true"}, el("i", {style: `width:${percent(r.g2b, r.n)}%`})), el("span", {class: "num"}, `${r.g2b} of ${r.n}`, el("small", {}, `${percent(r.g2b, r.n)}%`))))));
}

// ---------- on the dashboard: the short form ----------
async function simulationsCard() {
  const x = await simulations(), three = x.trucks.filter(t => t.alone && t.g2b), a = countOf(three, "alone"), b = countOf(three, "g2b");
  const line = (name, c, k) => el("div", {class: "duel"}, el("span", {}, name), el("span", {class: "meter " + k, "aria-hidden": "true"}, el("i", {style: `width:${percent(c.right, c.n)}%`})), el("b", {}, `${c.right} of ${c.n}`));
  return el("section", {class: "card"}, cardHead("Patram alone or with G2B?", "#/results", "All tests"), el("p", {class: "muted"}, "Right decisions about the trucks of the Playground"), line("Alone", a, "alone"), line("With G2B", b, "g2b"));
}
