"use strict";
// Test results, one part for each track, open to everybody: also before the login. Three pages for a track: the result, every single case with its paper, and Patram alone beside G2B.
// The numbers are those of the README files. The trucks come from simulations.json (make_results.py), the other cases from cases.json (make_cases.py); both are worked out from saved answers.

const RESULTS = [
  {of: "track-1", track: "Track 1, Playground", title: "Gate Clearance", main: "0 of 36", what: "trucks with a problem were let go in the BharatGen Playground, on 60 new trucks in other layouts", rows: [["Right decision, the same 60", "51 of 60 trucks", "6 of 24 good ones stopped"], ["The same workflow through the API", "53 of 60 right, 0 of 36 let go", ""], ["Patram alone in the Playground, the same 60", "30 of 60 right, 22 of 36 let go", ""], ["The pack of 15 trucks in the Playground", "14 of 15 right, 0 of 10 let go", "Patram alone: 7 right, 8 let go"], ["With a look behind page 3, 16 trucks in the Playground", "12 right, 0 of 6 foreign papers let go", "3 of 10 good ones stopped"], ["96 trucks drawn to be hard, sent to G2B", "84 right, 1 of 44 let go", ""], ["504 trucks in our first layout, sent to G2B; an older version had seen them", "497 right, 0 of 312 let go", "3 of 192 good ones stopped"], ["Patram alone, on 42 other trucks", "let go all 26 with a problem", ""]],
    limit: "Drawn papers, not real ones. A number with the same digit several times in a row can be misread: that let one hard truck go.", run: "python track1/dispatch/evaluate.py"},
  {of: "track-2", track: "Track 2, documents", title: "Ask Patram", main: "1 of 66", what: "questions got a wrong answer, on the newest and hardest set", rows: [["Right answers", "54 of 66", "the system before: 49, and 7 wrong shown"], ["Hindi questions right", "23 of 26", "before: 18"], ["No answer given", "11 of 66", ""], ["First test, 100 questions: wrong answers shown", "6%", "plain OCR text: 28%"]],
    limit: "We wrote these documents and questions ourselves, and 66 questions are few. The first try of this system had brought nothing on 70 other questions. On public reports there was no gain over OCR.", run: "python track2/evaluate.py"},
  {of: "track-3", track: "Track 3, zero silent errors", title: "Invoice Verification", main: "2 of 212", what: "wrong invoices were approved, in the newest eight sets", rows: [["Correct invoices approved without a person", "176 of 188", "93.6%"], ["Values accepted and wrong", "8 of 9,549", "Patram alone: 589"], ["Wrong invoices approved by Patram alone", "18 of 212", ""], ["Discount printed but not taken off", "0 of 14 approved", "the version before: 12"], ["Correct invoices with discounts, the last two sets", "54 of 56 approved", "before: 10 of 14"], ["Correct public invoices approved", "114 of 120", "95%"]],
    limit: "Synthetic invoices and a public set. Large amounts that touch the line of a narrow column can be misread.", run: "python track3/evaluate.py"},
  {of: "track-4", track: "Track 4, built for Bharat", title: "Purchase Register", main: "7 of 288", what: "bills had a wrong value that got through, 5 of them in Hindi", rows: [["Patram alone, same bills", "87 of 288", ""], ["Bills with an error stopped", "73 of 73", ""], ["Correct bills through without a person", "185 of 215", ""], ["Newest 60 Hindi bills, after a repair", "4 of 60", "the version before: 10"], ["On one Tesla T4, 4-bit", "1.8 pages a minute", "280 INR for 1,000 pages"]],
    limit: "Synthetic bills, 120 of them from a public set. Speed and cost were measured on 36 bills, before one more check was added, for a card that is always busy.", run: "python track4/run_track4.py --version 5 --own"},
  {of: "whole", track: "Real documents", title: "From Indian authorities, and phone photos", main: "25 of 30", what: "questions about four official circulars were answered right, half of the pages in Hindi", rows: [["Wrong answers shown", "2 of 30", "first run; later versions 3"], ["Three e-way bills in the government's manual, 26 values", "16 right, 3 wrong, 7 to a person", "Patram alone: 18 right, 8 wrong"], ["Five rulings of the Allahabad High Court, 30 values", "30 right, after a repair on the same five", "Patram alone: 28"], ["18 casual phone photos of our papers on a screen", "5 of 5 trucks decided right", "124 of 125 values right"]],
    limit: "Few documents. Not tested: a full set of real truck papers with stamps and handwriting. The pages are not in the repository, only the questions and the short answers.", run: "python track2/run_transport.py --count"},
  {of: "whole", track: "Payment and books", title: "The whole way, from the truck to the bank", main: "0 of 54", what: "purchases with a problem were paid, in three runs of 40 trucks", rows: [["Ended as it should", "120 of 120 trucks", ""], ["Transport of the last 40 trucks: due and paid", "18 of 18", ""], ["Transport not due, but paid", "0 of 22", ""]],
    limit: "A program played the person. 54 are few: the true rate of wrong payments could be as high as about 5%. No real money moved.", run: "python suite/flow_test.py --log third"},
  {of: "track-2", track: "Payment and books", title: "Archive: invoice against what was agreed", main: "0 of 22", what: "invoices that did not keep to a contract or memo were let through", rows: [["Good invoices stopped", "0 of 20", ""], ["Right verdict", "36 of 42", "5 left to a person"], ["Patram alone, same cases", "7 of 42", ""]],
    limit: "Drawn papers; the values of the invoices were given. All doubtful cases were Hindi memos. An earlier set of 52 cases let 2 of 28 through, both with Hindi memos; the rules were repaired after it.", run: "python suite/measure_archive.py --split final --from-cache"},
  {of: "whole", track: "Around the tracks", title: "Gate Camera", main: "18 of 18", what: "trucks were photographed and recognised by themselves", rows: [["Number read for sure and right", "18 of 18", ""], ["Films without a truck, but one reported", "0 of 12", ""], ["Trucks joined with the wrong papers", "0 of 544", ""]],
    limit: "28 drawn films from one camera angle; the engine was corrected on the same films. Two real recordings, without a truck, were tested apart from these. Joining was scored on the trucks of other tests, 504 of them without a picture.", run: "python suite/measure_cctv.py"},
];

const EVIDENCE = [  // address, name, what was tested, heading of the cases, its groups in simulations.json
  {id: "track-1", tab: "Track 1", name: "Truck papers", ask: "May this truck leave? Three papers must agree.", cases: "All 291 trucks", groups: ["Trucks"]},
  {id: "track-2", tab: "Track 2", name: "Questions to documents", ask: "Is the answer in the documents, and on which page?", cases: "All 66 questions", groups: ["Documents"]},
  {id: "track-3", tab: "Track 3", name: "Invoices without silent errors", ask: "May this invoice be approved without a person?", cases: "All 400 invoices", groups: ["Invoices"]},
  {id: "track-4", tab: "Track 4", name: "Shop bills in Hindi and English", ask: "Is every value of this bill right, or marked as doubtful?", cases: "All 60 newest Hindi bills", groups: ["Shop bills"]},
  {id: "whole", tab: "Payment", name: "From the truck to the payment", ask: "Was only paid what had to be paid?", cases: "", groups: ["Whole way", "Gate camera"]},
];
const EV = {show: {}, pick: {}, cases: null};
const evLink = (id, sub) => "#/results" + (id ? "/" + id : "") + (sub ? "/" + sub : "");
const evCases = async () => EV.cases = EV.cases || await fetch("/static/cases.json").then(r => { if (!r.ok) throw new Error("The cases are not there"); return r.json(); });

const scoreCard = r => el("section", {class: "card"}, el("h2", {}, el("span", {class: "track"}, r.track), r.title), el("div", {class: "figure"}, el("b", {}, r.main), r.title === "Gate Camera" ? "" : odds(r.main), r.what),
  el("table", {}, el("tbody", {}, r.rows.map(x => el("tr", {}, x.map(y => el("td", {}, y)))))), el("p", {class: "muted"}, el("b", {}, "Limits. "), r.limit), el("code", {}, r.run));

// ---------- every single case: a list, and the chosen one with its paper ----------
const VERDICT3 = {APPROVE: "Approve", FLAG: "Do not pay", REVIEW: "Give it to a person", NONE: "No clear answer"};
const SAYS = {  // state -> its name and its colour
  "track-2": {right: ["Right", "ok"], none: ["No answer given", "person"], wrong: ["Wrong answer shown", "bad"]},
  "track-3": {right: ["Right", "ok"], stopped: ["Correct invoice, but stopped", "person"], other: ["Stopped, but not as expected", "other"], wrong: ["Wrong invoice approved", "bad"]},
  "track-4": {right: ["Every value sure and right", "ok"], person: ["Some values left to a person", "person"], wrong: ["A wrong value taken as sure", "bad"]},
};
const ABOUT = {
  "track-2": "Our own documents, English and Hindi: scans, photos and clean pages. The system had not seen them before the test. The answer was written down first.",
  "track-3": "The newest eight sets of invoices, drawn by a program. 212 of the 400 are wrong or damaged on purpose.",
  "track-4": "Drawn Hindi bills: print, handwriting font and photos. Each has twelve values. A value is either taken as sure, or marked for a person.",
};
const facts = (...rows) => el("dl", {class: "facts"}, rows.filter(Boolean).map(([k, v, s]) => el("div", {class: s || ""}, el("dt", {}, k), el("dd", {}, v))));
const SHOWS = {
  "track-2": c => [facts(["Written down before the test", c.must ? `The answer must hold: ${c.must}` : "The documents do not hold the answer"], ["G2B", c.said || "No answer: not found, or not sure enough", SAYS["track-2"][c.state][1]], c.rule && ["The sentence it used", c.rule], c.cited.length && ["Pages it names", c.cited.join(", ")])],
  "track-3": c => [facts(["Written down before the test", VERDICT3[c.expected]], ["Patram alone, one question", VERDICT3[c.alone], c.alone === c.expected ? "ok" : c.alone === "APPROVE" ? "bad" : "person"], ["G2B", VERDICT3[c.said], SAYS["track-3"][c.state][1]]), el("p", {}, c.text)],
  "track-4": c => [el("div", {class: "scroll"}, el("table", {class: "values"}, el("thead", {}, el("tr", {}, ["Value", "On the bill", "Patram alone", "G2B", ""].map(t => el("th", {}, t)))),
    el("tbody", {}, c.rows.map(([name, gold, alone, mine, s]) => el("tr", {class: s}, [name, gold ?? "cannot be read", alone ?? "not read", mine ?? "not read"].map(v => el("td", {}, String(v))), el("td", {}, {ok: "Sure", person: "To a person", wrong: "Sure, but wrong"}[s]))))))],
};

function caseBoard(id, list) {
  const says = SAYS[id], box = el("section", {class: "sim cases"});
  const show = () => {
    const state = EV.show[id] || "", mine = list.filter(c => !state || c.state === state), c = mine.find(x => x.id === EV.pick[id]) || mine[0], top = box.querySelector("ol") && box.querySelector("ol").scrollTop;
    const lamp = s => el("i", {class: "mark " + says[s][1], "aria-hidden": "true"});
    const names = mine.map(x => el("li", {}, el("button", {type: "button", "aria-pressed": String(x === c), onclick: () => { EV.pick[id] = x.id; show(); }}, lamp(x.state), el("span", {lang: x.lang === "hi" ? "hi" : null}, id === "track-2" ? x.title : `${x.id}: ${tidyName(x.title)}`))));
    const menu = el("ol", {}, names);
    box.replaceChildren(el("p", {class: "lead"}, ABOUT[id]),
      el("div", {class: "filters", role: "group", "aria-label": "Show"}, [["", "All", list.length], ...Object.entries(says).map(([s, [t]]) => [s, t, list.filter(x => x.state === s).length])].map(([s, t, n]) =>
        el("button", {type: "button", class: "quiet", "aria-pressed": String(s === state), onclick: () => { EV.show[id] = s; EV.pick[id] = null; show(); }}, s ? lamp(s) : "", `${t} `, el("b", {}, n)))),
      el("div", {class: "casebook"}, menu, el("article", {"aria-live": "polite"}, el("h3", {lang: c.lang === "hi" ? "hi" : null}, id === "track-2" ? c.title : `${c.id}: ${tidyName(c.title)}`), el("p", {class: "verdict " + says[c.state][1]}, says[c.state][0]), SHOWS[id](c),
        el("div", {class: "sheets"}, c.pages.map((_, k) => el("a", {href: `/api/evidence/${id}/${c.id.replace("/", ":")}/${k + 1}`, target: "_blank", rel: "noopener"}, el("img", {src: `/api/evidence/${id}/${c.id.replace("/", ":")}/${k + 1}`, alt: `Page ${k + 1} of ${c.id}`, loading: "lazy"})))))));
    if (top) menu.scrollTop = top;
  };
  show();
  return box;
}

// ---------- the pages ----------
async function evidence(id, sub) {
  const t = EVIDENCE.find(x => x.id === id), mine = r => t.groups.includes(r.group);
  const tabs = el("nav", {class: "evtabs", "aria-label": "Tracks"}, [{id: "", tab: "Overview"}, ...EVIDENCE].map(x => el("a", {href: evLink(x.id), "aria-current": x.id === (t ? t.id : "") ? "page" : null}, x.tab)));
  if (!t) return [el("h1", {}, "Test results"), el("p", {class: "lead"}, "Measured on pages that were not used to build the program, except where a line says so, the gate camera, and most trucks that G2B itself read again. Every answer of Patram is saved, so each number can be worked out again without a key or a GPU."), tabs,
    el("div", {class: "evcards"}, EVIDENCE.map(x => { const r = RESULTS.find(y => y.of === x.id); return el("a", {href: evLink(x.id)}, el("small", {}, x.tab), el("h2", {}, x.name), el("p", {class: "ask"}, x.ask), el("p", {class: "big"}, el("b", {}, r.main), " ", r.what)); })),
    el("p", {class: "muted"}, "The papers shown here are drawn by a program. They belong to no real person or company.")];
  const pages = [["", "Result"], ...(t.cases ? [["cases", t.cases]] : []), ["compare", "Patram alone or with G2B"]];
  if (!pages.some(([k]) => k === (sub || ""))) sub = "";
  const head = [el("h1", {}, el("small", {}, t.tab), " ", t.name), el("p", {class: "lead"}, t.ask), tabs, el("p", {class: "chips evsub"}, pages.map(([k, name]) => el("a", {class: "button quiet", href: evLink(t.id, k), "aria-current": k === (sub || "") ? "page" : null}, name)))];
  if (sub === "cases") return [...head, id === "track-1" ? truckBoard(await simulations()) : caseBoard(id, (await evCases())[id])];
  if (sub === "compare") {
    const x = await simulations(), right = x.right.filter(mine), harm = x.harm.filter(mine), only = x.only.filter(mine);
    return [...head, right.length ? dots("Right answers", "Further to the right is better.", right, false) : "", harm.length ? dots("Mistakes that cost money", "Further to the left is better. These are cases that should have been stopped, or wrong values and answers.", harm, true) : "", only.length ? onlyG2B(only) : ""].filter(Boolean);
  }
  return [...head, el("div", {class: "results"}, RESULTS.filter(r => r.of === t.id).map(scoreCard))];
}

async function pageResults(turn, id, sub) {  // inside the application
  const parts = await evidence(id, sub);
  if (turn === showing) main.replaceChildren(...parts);
}

const wantsEvidence = () => /^#\/results(\/|$)/.test(location.hash);
async function openEvidence() {  // before the login
  stopGate();
  const parts = await evidence(...location.hash.split("/").slice(2)).catch(e => [el("h1", {}, "Test results"), el("p", {}, e.message)]);
  if (!wantsEvidence() || FRONT.who) return;
  const box = document.getElementById("front");
  box.replaceChildren(el("div", {class: "evidence"}, el("div", {class: "evtop"}, el("a", {class: "brand", href: "#/"}, el("strong", {}, "G2B"), " ", el("span", {}, "Verify Prior to Pay")), el("a", {class: "button", href: "#/"}, FRONT.demo ? "Try the demo" : "First page")), el("main", {}, parts)));
}
