"use strict";
// The camera at the gate: recordings, live cameras, and every picture that was taken by itself.

const SEEN = {asking: ["running", "Patram is looking"], reading: ["running", "Patram is looking"], truck: ["ok", "Truck"], again: ["none", "The same truck again"], aside: ["none", "Set aside"], vehicle: ["none", "Another vehicle"], none: ["none", "No vehicle"],
  unclear: ["person", "No clear answer"], failed: ["failed", "Patram did not answer"], demo: ["person", "Not in the demo"]};
const TOOK = {stopped: "Taken when it stood still", passed: "Taken while it drove through", end: "Nothing drove in: last picture of the recording", photo: "Taken by a person when the gate opened"};

async function pageCamera(turn) {
  const [seen, films, cams, dirs, webs, items, wait] = await Promise.all([call("camera/v1/sightings"), call("camera/v1/films"), call("camera/v1/cameras"), call("camera/v1/folders"), call("camera/v1/links"), call("inbox/v1/items").catch(() => []), call("waiting").catch(() => NOROOM)]);
  if (turn !== showing) return;
  counted(items);
  const sets = items.filter(x => x.state === "ready" && x.module === "trucks" && x.order.length === 3);
  const plate = x => x.plate ? el("p", {class: "same"}, x.plate.state === "sure" ? el("b", {}, x.plate.value) : "Its number could not be read with certainty") : "";
  const withPapers = (x, files) => guarded(async () => {
    const pic = await fetch(`/api/camera/v1/sightings/${x.id}/truck.png`);
    if (!pic.ok) throw new Error("The picture is missing");
    const txn = await begin("trucks", [...await files(), [await pic.blob(), `camera_${x.id}.png`]], x.at.slice(0, 10));
    await call(`camera/v1/sightings/${x.id}/used`, {txn});
  });
  const paper = samples.find(s => s.module === "trucks" && s.title === "Papers agree");
  const place = x => wait.trucks.find(t => t.id === x.id), mine = x => { const t = place(x); return t ? [...sets.filter(s => t.papers.includes(s.id)), ...sets.filter(s => !t.papers.includes(s.id))] : sets; };
  const fits = (x, s) => { const t = place(x); return t && t.papers.includes(s.id); };
  const waits = x => { const t = place(x); return t ? el("p", {}, badge(...TRUCK_WAITS[t.state]), t.state === "here" ? "" : ` for ${lasting(t.minutes)}`) : ""; };
  const card = x => el("li", {class: "letter seen" + (x.state === "truck" && !x.txn ? "" : " old")},
    el("a", {href: `/api/camera/v1/sightings/${x.id}/camera.jpg`, target: "_blank"}, el("img", {src: `/api/camera/v1/sightings/${x.id}/camera.jpg`, alt: `Picture of the camera, ${x.at.replace("T", " ")}`, loading: "lazy"})),
    el("div", {}, el("h2", {}, x.at.slice(11, 19)), el("p", {class: "muted"}, `${x.source}, ${date(x.at)}`), el("p", {}, badge(...SEEN[x.state])), plate(x), waits(x), el("p", {class: "muted"}, TOOK[x.why])),
    el("div", {class: "do"}, x.txn ? x.txns.map(t => el("a", {class: "button quiet", href: "#/tx/" + t}, "Open " + t)) : x.state === "truck" ? [
        mine(x).map(s => el("button", {class: fits(x, s) ? "" : "quiet", onclick: meet(s.id, x.id)}, `Compare with the papers of ${s.name || s.sender}`)),
        el("label", {class: "button" + (sets.some(s => fits(x, s)) ? " quiet" : "")}, "Add its papers", el("input", {type: "file", multiple: true, accept: "image/*,application/pdf", "aria-label": "Tax invoice, e-way bill and lorry receipt", onchange: ev => { const f = [...ev.target.files]; if (f.length) withPapers(x, async () => f.map(y => [y, y.name]))(); }})),
        x.source === "Sample recording" && paper ? el("button", {class: "quiet", onclick: withPapers(x, async () => [[await (await fetch("/api/samples/" + paper.file)).blob(), paper.file]])}, "Use the sample papers") : "",
        el("button", {class: "quiet", onclick: guarded(async () => { await call(`camera/v1/sightings/${x.id}/aside`, {}); draw(); })}, "Needs no papers")]
      : x.state === "failed" ? el("button", {class: "quiet", onclick: guarded(async () => { await call(`camera/v1/sightings/${x.id}/retry`, {}); draw(); })}, "Ask again") : ""));
  const began = el("input", {type: "datetime-local", value: TODAY + "T08:00", max: TODAY + "T23:59", "aria-label": "Start of the recording"});
  const last = films[0], plays = last && [".webm", ".mp4"].includes(last.ending);
  const old = document.querySelector("#film"), show = plays ? old && old.dataset.id === String(last.id) ? old : el("video", {id: "film", "data-id": last.id, src: `/api/camera/v1/films/${last.id}/file`, controls: true, muted: true, playsinline: true}) : "";
  PICTURE.last = Math.max(0, ...seen.map(x => x.id));
  main.replaceChildren(el("h1", {}, "Gate Camera"), el("p", {class: "lead"}, "Pictures taken when the gate opens, or taken out of a recording. Patram says whether it is a truck and reads its number; the program finds its papers. The result stands in the ", el("a", {href: "#/arrivals"}, "log of arrivals"), "."),
    el("ul", {class: "links", "aria-label": "Where the pictures come from"}, webs.map(d => linked(d.name, el("a", {href: d.address.replace(/[^/]*$/, ""), target: "_blank", rel: "noreferrer"}, d.address), d.said, d.looked)), dirs.map(d => linked("Folder", d.path, d.said, "")), cams.map(c => linked(c.name, "Live camera", c.said, "")),
      dirs.length + webs.length + cams.length ? "" : el("li", {class: "bad"}, el("i", {}), el("span", {}, el("strong", {}, "Nothing is connected"), el("small", {}, el("a", {href: "#/settings/camera"}, "Connect a folder, a web address or a camera"))))),
    monitor(seen, card),
    el("div", {class: "two feeds"},
      el("section", {class: "card"}, el("h2", {}, "Pictures from the gate"), el("p", {class: "muted"}, "One or more pictures of trucks. Day and time are taken from the picture."), el("label", {class: "button"}, "Choose pictures", el("input", {type: "file", multiple: true, accept: "image/*", "aria-label": "Pictures of trucks at the gate", onchange: ev => guarded(async () => {
          const f = new FormData(); if (!ev.target.files.length) return;
          [...ev.target.files].forEach(x => f.append("files", x, x.name)); await call("camera/v1/photos", f); draw(); })()})), tryGate(),
        el("p", {}, el("a", {href: "#/settings/camera"}, "Connect a folder or a web address"))),
      el("section", {class: "card"}, el("h2", {}, "Look through a recording"), el("p", {class: "muted"}, "A film exported from the app of your camera: mp4, webm, avi, mkv, mov, ts or dav, up to 40 MB."), el("label", {class: "row"}, "It starts at", began),
        el("div", {class: "row"}, el("label", {class: "button"}, "Choose a recording", el("input", {type: "file", accept: "video/*,.dav,.mkv,.ts", "aria-label": "Recording of the gate camera", onchange: ev => guarded(async () => {
            const f = new FormData(), x = ev.target.files[0]; if (!x) return;
            f.append("file", x, x.name); f.append("began", began.value); began.defaultValue = began.value; await call("camera/v1/films", f); draw(); })()})),
          el("button", {class: "quiet", onclick: guarded(async () => { await call("camera/v1/sample", {}); draw(); })}, "Use the sample recording")),
        last ? el("p", {}, badge({done: "ok", failed: "failed"}[last.state] || "running", {done: "Looked through", failed: "Not read"}[last.state] || "Looking through"), ` ${last.name}${last.said ? ": " + last.said : ""}`) : ""),
      el("section", {class: "card"}, plays ? [el("h2", {}, last.name), show] : [el("h2", {}, "Live cameras"), cams.length ? "" : el("p", {class: "muted"}, "No camera is connected.")],
        cams.length ? el("ul", {class: "plain"}, cams.map(c => el("li", {}, el("strong", {}, c.name), el("small", {}, c.said)))) : "", el("p", {}, el("a", {href: "#/settings/camera"}, "Connect a live camera")))));
  if (seen.some(x => ["asking", "reading"].includes(x.state)) || films.some(f => ["queued", "running"].includes(f.state))) again(); else fresh(turn);
}

const GOOD = said => /new|connected|picture/i.test(said || "") && !/not|cannot|error/i.test(said || "") || !said;
const linked = (name, where, said, looked) => el("li", {class: GOOD(said) ? "" : "bad"}, el("i", {role: "img", "aria-label": GOOD(said) ? "Connected" : "Not connected"}), el("span", {}, el("strong", {}, name), el("small", {}, where), el("small", {}, said || "Connected", looked ? `, looked at ${looked.slice(11, 19)}` : "")));
function fresh(turn) {  // a new picture shows up within seconds, without drawing the page again and again
  clearTimeout(timer);
  timer = setTimeout(async () => {
    if (turn !== showing) return;
    const now = await call("camera/v1/sightings").catch(() => null);
    if (turn !== showing) return;
    if (now && now.length && Math.max(...now.map(x => x.id)) !== PICTURE.last && !typing()) return draw();
    fresh(turn);
  }, 4000);
}
const PICTURE = {last: 0};

async function tabCamera() {
  const [cams, dirs, webs] = await Promise.all([call("camera/v1/cameras"), call("camera/v1/folders"), call("camera/v1/links")]);
  return [el("section", {class: "card"}, el("h2", {}, "Web addresses with pictures"), webs.length ? el("ul", {class: "plain"}, webs.map(d => el("li", {class: "source"}, el("div", {}, el("strong", {}, d.name), el("small", {}, d.address), el("small", {}, d.said)),
      el("button", {class: "quiet", onclick: guarded(async () => { await call(`camera/v1/links/${d.id}/remove`, {}); toast("Removed. Its pictures stay."); draw(); })}, "Remove")))) : el("p", {class: "muted"}, "No web address is connected.")),
    el("form", {class: "card", onsubmit: guarded(async () => { await call("camera/v1/links", {name: val("linkname"), address: val("linkaddress")}); toast("Connected. New pictures are read within seconds"); draw(); })},
      el("h2", {}, "Connect a web address"), el("p", {class: "muted"}, "The cloud or the disk where your gate camera puts its pictures. G2B looks every four seconds and only reads."),
      input("linkname", "Name", "", {required: true, maxlength: 60, placeholder: "Gate 1"}), input("linkaddress", "Address", "", {required: true, type: "url", placeholder: "https://camera-g2b.muwahid.org/pictures.json"}, "A list of pictures as JSON, or a folder page of a web server. The address of our example cloud stands above"), el("button", {}, "Connect")),
    el("section", {class: "card"}, el("h2", {}, "Folders with pictures and recordings"), dirs.length ? el("ul", {class: "plain"}, dirs.map(d => el("li", {class: "source"}, el("div", {}, el("strong", {}, d.path), el("small", {}, d.said)),
      el("button", {class: "quiet", onclick: guarded(async () => { await call(`camera/v1/folders/${d.id}/remove`, {}); toast("Removed. The folder itself stays as it is."); draw(); })}, "Remove")))) : el("p", {class: "muted"}, "No folder is connected.")),
    folderForm("camfolder", "Connect a folder", "Pictures taken when the gate opens, and recordings of a camera up to 40 MB. New files are looked at within seconds.", "camera/v1/folders"),
    el("section", {class: "card"}, el("h2", {}, "Live cameras"), cams.length ? el("ul", {class: "plain"}, cams.map(c => el("li", {class: "source"}, el("div", {}, el("strong", {}, c.name), el("small", {}, c.address), el("small", {}, c.said)),
      el("button", {class: "quiet", onclick: guarded(async () => { await call(`camera/v1/cameras/${c.id}/remove`, {}); toast("Removed. Its pictures stay."); draw(); })}, "Remove")))) : el("p", {class: "muted"}, "No camera is connected.")),
    el("form", {class: "card", onsubmit: guarded(async () => { await call("camera/v1/cameras", {name: val("camname"), address: val("camaddress"), user: val("camuser"), password: val("campass")}); toast("The camera is connected"); draw(); })},
      el("h2", {}, "Connect a camera"), el("p", {class: "muted"}, "Any camera with RTSP on the same network. The stream stays on this computer; only the picture of a vehicle is shown to Patram."),
      input("camname", "Name", "", {required: true, maxlength: 60, placeholder: "Gate 1"}), input("camaddress", "Address", "", {required: true, placeholder: "rtsp://192.168.1.20:554/cam/realmonitor?channel=1&subtype=0"}, "This form of address is usual for Imou and Dahua. Switch RTSP on in the camera first."),
      input("camuser", "User", "admin"), input("campass", "Password", "", {type: "password", autocomplete: "new-password"}, "For Imou the device password, or the safety code on the label of the camera. Kept on this computer, never shown again"), el("button", {}, "Connect"))];
}
