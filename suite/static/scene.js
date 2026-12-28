"use strict";
// The drawings of the first page. front.js moves them; first.css holds their animations.

const GATE = `<svg viewBox="0 0 520 510" role="img" aria-label="A goods truck at the gate">
  <defs><clipPath id="g2bGate"><rect x="-44" y="60" width="608" height="450"/></clipPath><clipPath id="g2bGlass"><path d="M144 210h110v76H137zM266 210h110l7 76H266z"/></clipPath></defs>
  <path d="M30 340V292h44v-22h52v22h40v-40l34 18v-18l34 18v-18l34 18v70zM330 340v-58h70v-24h46v24h44v58z" fill="#0a3022"/>
  <path d="M238 338h44L476 510H44z" fill="#08271c"/>
  <path d="M260 344v10M260 364v16M260 392v24M260 432v34" stroke="#d6e5dc" stroke-width="5"/>
  <g clip-path="url(#g2bGate)"><g class="truck">
  <polygon points="128,372 180,372 150,510 -40,510" fill="#f7c600" opacity=".15"/><polygon points="340,372 392,372 560,510 370,510" fill="#f7c600" opacity=".15"/>
  <ellipse cx="260" cy="476" rx="180" ry="15" fill="#041a12"/>
  <rect x="142" y="414" width="54" height="62" rx="9" fill="#0a0f0d"/><rect x="324" y="414" width="54" height="62" rx="9" fill="#0a0f0d"/>
  <path class="tread" d="M156 416v58M169 416v58M182 416v58M338 416v58M351 416v58M364 416v58" stroke="#4a5851" stroke-width="8" stroke-dasharray="8 6"/>
  <g class="idle">
  <rect x="104" y="106" width="312" height="296" rx="8" fill="#8a3f1c"/><path d="M382 106h26q8 0 8 8v288h-34z" fill="#6b2e12"/>
  <path d="M146 112v280M184 112v280M222 112v280M298 112v280M336 112v280M374 112v280" stroke="#6b2e12" stroke-width="4"/>
  <path d="M104 122h312" stroke="#f7c600" stroke-width="7" stroke-dasharray="14 10"/>
  <path d="M126 190q4-26 30-26h208q26 0 30 26l8 212H118z" fill="#f5a91b"/><path d="M372 164q19 3 22 26l8 212h-26z" fill="#d6860c"/>
  <rect x="126" y="140" width="268" height="46" rx="8" fill="#d93a20"/><rect x="131" y="145" width="258" height="36" rx="5" fill="none" stroke="#ffd23a" stroke-width="2"/>
  <g transform="translate(151 163)" fill="#ffd23a"><path d="M0 11C-7 4-7-6 0-13 7-6 7 4 0 11z"/><path d="M-2 11C-14 9-17 0-15-7-7-5-3 2-2 11zM2 11C14 9 17 0 15-7 7-5 3 2 2 11z" fill="#ff9d2b"/></g><g transform="translate(369 163)" fill="#ffd23a"><path d="M0 11C-7 4-7-6 0-13 7-6 7 4 0 11z"/><path d="M-2 11C-14 9-17 0-15-7-7-5-3 2-2 11zM2 11C14 9 17 0 15-7 7-5 3 2 2 11z" fill="#ff9d2b"/></g>
  <text x="260" y="172" text-anchor="middle" fill="#ffffff" font-weight="700" font-size="26" letter-spacing=".5">GOODS CARRIER</text>
  <g fill="#ffffff"><g class="dots"><circle cx="146" cy="196" r="4.5"/><circle cx="184" cy="196" r="4.5"/><circle cx="222" cy="196" r="4.5"/><circle cx="260" cy="196" r="4.5"/><circle cx="298" cy="196" r="4.5"/><circle cx="336" cy="196" r="4.5"/><circle cx="374" cy="196" r="4.5"/></g><g class="dots late"><circle cx="165" cy="196" r="4.5"/><circle cx="203" cy="196" r="4.5"/><circle cx="241" cy="196" r="4.5"/><circle cx="279" cy="196" r="4.5"/><circle cx="317" cy="196" r="4.5"/><circle cx="355" cy="196" r="4.5"/></g></g>
  <path d="M144 210h110v76H137zM266 210h110l7 76H266z" fill="#173f4c"/>
  <g clip-path="url(#g2bGlass)"><path class="shine" d="M150 200h54l-32 96h-54z" fill="#8fc2cf" opacity=".6"/></g>
  <path d="M200 284l38-34M326 284l38-34" stroke="#0a0f0d" stroke-width="4" stroke-linecap="round"/>
  <circle cx="144.0" cy="214.0" r="6.4" fill="#ffd23a"/><circle cx="155.6" cy="218.7" r="6.4" fill="#ff8a1f"/><circle cx="167.2" cy="222.3" r="6.4" fill="#ffd23a"/><circle cx="178.8" cy="224.9" r="6.4" fill="#ff8a1f"/><circle cx="190.4" cy="226.5" r="6.4" fill="#ffd23a"/><circle cx="202.0" cy="227.0" r="6.4" fill="#ff8a1f"/><circle cx="213.6" cy="226.5" r="6.4" fill="#ffd23a"/><circle cx="225.2" cy="224.9" r="6.4" fill="#ff8a1f"/><circle cx="236.8" cy="222.3" r="6.4" fill="#ffd23a"/><circle cx="248.4" cy="218.7" r="6.4" fill="#ff8a1f"/><circle cx="260.0" cy="214.0" r="6.4" fill="#ffd23a"/><circle cx="271.6" cy="218.7" r="6.4" fill="#ff8a1f"/><circle cx="283.2" cy="222.3" r="6.4" fill="#ffd23a"/><circle cx="294.8" cy="224.9" r="6.4" fill="#ff8a1f"/><circle cx="306.4" cy="226.5" r="6.4" fill="#ffd23a"/><circle cx="318.0" cy="227.0" r="6.4" fill="#ff8a1f"/><circle cx="329.6" cy="226.5" r="6.4" fill="#ffd23a"/><circle cx="341.2" cy="224.9" r="6.4" fill="#ff8a1f"/><circle cx="352.8" cy="222.3" r="6.4" fill="#ffd23a"/><circle cx="364.4" cy="218.7" r="6.4" fill="#ff8a1f"/><circle cx="376.0" cy="214.0" r="6.4" fill="#ffd23a"/>
  <path d="M108 236H84v46h16M412 236h24v46h-16" fill="none" stroke="#0a0f0d" stroke-width="7" stroke-linejoin="round"/>
  <rect x="72" y="236" width="20" height="48" rx="5" fill="#0a0f0d"/><rect x="76" y="241" width="12" height="38" rx="3" fill="#7fb0bd"/><rect x="428" y="236" width="20" height="48" rx="5" fill="#0a0f0d"/><rect x="432" y="241" width="12" height="38" rx="3" fill="#7fb0bd"/>
  <g transform="translate(82 284)"><g class="swing"><path d="M0 0v12" stroke="#0a0f0d" stroke-width="3"/><circle cx="0" cy="14" r="6" fill="#d93a20"/><path d="M-6 18h12l5 44H-11z" fill="#0a0f0d"/><path d="M-8 34h16" stroke="#f7c600" stroke-width="5"/></g></g><g transform="translate(438 284)"><g class="swing"><path d="M0 0v12" stroke="#0a0f0d" stroke-width="3"/><circle cx="0" cy="14" r="6" fill="#d93a20"/><path d="M-6 18h12l5 44H-11z" fill="#0a0f0d"/><path d="M-8 34h16" stroke="#f7c600" stroke-width="5"/></g></g>
  <rect x="122" y="296" width="276" height="20" fill="#d93a20"/>
  <path d="M122 316l11.5-20 11.5 20 11.5-20 11.5 20 11.5-20 11.5 20 11.5-20 11.5 20 11.5-20 11.5 20 11.5-20 11.5 20 11.5-20 11.5 20 11.5-20 11.5 20 11.5-20 11.5 20 11.5-20 11.5 20 11.5-20 11.5 20 11.5-20 11.5 20z" fill="#1f7a55"/>
  <rect x="192" y="326" width="136" height="60" rx="6" fill="#10231b"/><path d="M202 340h116M202 352h116M202 364h116M202 376h116" stroke="#6d8a7d" stroke-width="3"/>
  <rect x="188" y="322" width="144" height="68" rx="9" fill="none" stroke="#d93a20" stroke-width="5"/>
  <circle cx="154" cy="356" r="36" fill="#fff4c4" opacity=".28"/><circle cx="366" cy="356" r="36" fill="#fff4c4" opacity=".28"/>
  <circle cx="154" cy="356" r="26" fill="#10231b"/><circle cx="154" cy="356" r="20" fill="#fff4c4"/><circle cx="366" cy="356" r="26" fill="#10231b"/><circle cx="366" cy="356" r="20" fill="#fff4c4"/>
  <rect x="100" y="394" width="320" height="50" rx="8" fill="#e9efec"/>
  <path d="M112 444l16-50h16l-16 50zM150 444l16-50h10l-16 50zM360 444l-16-50h10l16 50zM392 444l-16-50h16l16 50z" fill="#d93a20"/>
  <rect x="177" y="388" width="166" height="62" rx="6" fill="#f7c600" stroke="#10231b" stroke-width="4"/>
  <text x="260" y="429" text-anchor="middle" fill="#10231b" font-weight="700" font-size="28" class="plate">MH 19 DA 2278</text>
  </g></g></g>
  <rect x="8" y="40" width="22" height="444" fill="#dfe9e4"/><rect x="490" y="40" width="22" height="444" fill="#dfe9e4"/>
  <rect x="-6" y="14" width="532" height="74" rx="6" fill="#ffffff"/>
  <text x="18" y="63" fill="#0d3b2a" font-weight="700" class="sign"></text>
  <text x="504" y="59" text-anchor="end" fill="#3c5a4c" font-weight="500" font-size="20">Purchase desk</text>
  <g class="arm left"><path d="M19 366H252" stroke="#ffffff" stroke-width="15"/><path d="M42 366H252" stroke="#d93a20" stroke-width="15" stroke-dasharray="26 26"/></g>
  <g class="arm right"><path d="M501 366H268" stroke="#ffffff" stroke-width="15"/><path d="M478 366H268" stroke="#d93a20" stroke-width="15" stroke-dasharray="26 26"/></g>
  <rect x="2" y="348" width="34" height="136" rx="4" fill="#f7c600"/><rect x="484" y="348" width="34" height="136" rx="4" fill="#f7c600"/>
  </svg>`;

const BOOK = `<svg width="216" height="112" viewBox="0 0 216 112" aria-hidden="true"><path d="M108 14C84 2 40 2 8 10v92c32-8 76-8 100 4 24-12 68-12 100-4V10C176 2 132 2 108 14z" fill="#ffffff" stroke="#10231b" stroke-width="3" stroke-linejoin="round"/><path d="M108 14v92" stroke="#10231b" stroke-width="3"/><path d="M24 30q34-6 68 2M24 50q34-6 68 2M24 70q34-6 68 2M124 32q34-8 68-2M124 72q34-8 68-2" fill="none" stroke="#9db5a9" stroke-width="4" stroke-linecap="round"/><path d="M124 52q34-8 68-2" fill="none" stroke="#f2a516" stroke-width="13"/></svg>`;

const PHONE = `<svg viewBox="0 0 560 360" role="img" aria-label="A phone photographing the number plate of the truck">
  <rect x="24" y="44" width="512" height="272" rx="34" fill="#14523a"/><rect x="0" y="126" width="560" height="112" fill="#e9efec"/><path d="M0 238l36-112h36L36 238zM84 238l36-112h22L106 238zM560 238l-36-112h-36l36 112zM476 238l-36-112h-22l36 112z" fill="#d93a20"/>
  <rect x="84" y="120" width="392" height="124" rx="12" fill="#f7c600" stroke="#10231b" stroke-width="7"/><text x="280" y="205" text-anchor="middle" fill="#10231b" font-weight="700" font-size="68">MH 19 DA 2278</text>
  <rect x="24" y="44" width="512" height="272" rx="34" fill="none" stroke="#10231b" stroke-width="20"/>
  <path d="M62 112V82h30M468 82h30v30M498 248v30h-30M92 278H62v-30" fill="none" stroke="#ffffff" stroke-width="8" stroke-linecap="round" stroke-linejoin="round"/>
  </svg>`;
