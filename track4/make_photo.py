"""Bills to photograph with a phone, from the screen or from paper: 6 filled in with handwriting fonts, 6 printed by a machine. All values are invented.

  python track4/make_photo.py --out ../CETAK/nota_toko

Writes S01.png to S12.png, truth.jsonl, a page to show them one after the other (LAYAR.html) and a PDF for printing.
A handwriting font is not handwriting. The code in the corner says which bill a photo shows, so that the photo can be scored.
"""
from __future__ import annotations

import argparse
import json
import random
import re
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import make_hindi as H

KINDS = [("tulisan tangan (huruf tiruan)", "book")] * 6 + [("struk kasir, cetak termal", "slip")] * 3 + [("printer kantor", "two"), ("printer kantor", "print"), ("printer kantor", "two")]
FAULT = {4: ["R3"], 8: ["R8_total"], 11: ["R1"]}  # three bills hold a mistake that G2B must find
SHOW = """<!doctype html><html lang="id"><meta charset="utf-8"><meta name="viewport" content="width=device-width"><title>Nota untuk difoto</title>
<style>body{margin:0;background:#3a3d3b;color:#fff;font:16px system-ui;height:100vh;display:flex;flex-direction:column}header{display:flex;gap:12px;align-items:center;padding:8px 16px}button{font:inherit;padding:8px 16px}
main{flex:1;min-height:0;display:flex;justify-content:center}img{max-width:100%;max-height:100%;object-fit:contain;background:#fff}span{flex:1}</style>
<header><button id="b">Sebelumnya</button><button id="n">Berikutnya</button><span id="t"></span><small>Panah kiri dan kanan juga bisa. F11 untuk layar penuh.</small></header><main><img id="i" alt=""></main>
<script>const L=LIST;let k=0;const s=()=>{i.src=L[k][0];t.textContent=`${k+1} dari ${L.length}: ${L[k][1]}`};const g=d=>{k=(k+d+L.length)%L.length;s()};
const i=document.getElementById("i"),t=document.getElementById("t");n.onclick=()=>g(1);b.onclick=()=>g(-1);onkeydown=e=>{if(e.key==="ArrowRight")g(1);if(e.key==="ArrowLeft")g(-1)};s();</script></html>"""


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    out = Path(ap.parse_args().out)
    out.mkdir(parents=True, exist_ok=True)
    rng, jobs, rows = random.Random(261299), [], []
    for k, (what, layout) in enumerate(KINDS):
        code, c = f"S{k + 1:02d}", H.build(k, FAULT.get(k, []), rng)
        text, w, h = H.page(c, layout, False, rng)
        if layout == "book":  # no two words of a hand stand alike
            text = re.sub(r"<b class=v>", lambda m: f'<b class=v style="display:inline-block;transform:rotate({rng.uniform(-1.6, 1.6):.1f}deg) translateY({rng.uniform(-3, 3):.0f}px) scale({rng.uniform(.94, 1.1):.2f})">', text)
        jobs.append((text + f'<div style="position:absolute;right:14px;top:8px;font:700 24px Arial">{code}</div>', w, h, out / f"{code}.png"))
        rows.append({"case_id": code, "kind": what, "condition": "photo", "layout": layout, "digits": "latin", "image": f"{code}.png", "plan": "+".join(FAULT.get(k, [])) or "clean", "expected_decision": c["decision"], "expected_failed_rules": c["failed"], "gold_fields": c["gold"]})
    with ThreadPoolExecutor(4) as pool:
        pages = list(pool.map(lambda j: H.shoot(*j[:3]), jobs))
    for img, j in zip(pages, jobs):
        img.save(j[3])
    pages[0].save(out / "cetak_nota_toko.pdf", save_all=True, append_images=pages[1:], resolution=150)
    (out / "truth.jsonl").write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8", newline="\n")
    (out / "LAYAR.html").write_text(SHOW.replace("LIST", json.dumps([[r["image"], r["kind"]] for r in rows])), encoding="utf-8", newline="\n")
    print(f"{len(rows)} bills in {out}")


if __name__ == "__main__":
    main()
