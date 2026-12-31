<!doctype html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=1920, height=1080">
<title>BlindSpot</title>
<script src="assets/gsap.min.js"></script>
<style>
@font-face { font-family: "Anek Latin"; src: url(assets/fonts/anek-ext.woff2) format("woff2"); font-weight: 100 800; font-stretch: 75% 125%; unicode-range: U+0100-02BA, U+20A0-20AB, U+20AD-20C4; }
@font-face { font-family: "Anek Latin"; src: url(assets/fonts/anek.woff2) format("woff2"); font-weight: 100 800; font-stretch: 75% 125%; unicode-range: U+0000-00FF, U+0131, U+0152-0153, U+2000-206F, U+20AC, U+2122, U+2212; }
:root { --bg: #0d0d0d; --panel: #161616; --line: #2e2e2e; --text: #f3f3f3; --quiet: #a9a9a9; --miss: #ff6596; --warn: #ffc555; --good: #5ddba5; }
* { margin: 0; padding: 0; box-sizing: border-box; }
html, body { width: 1920px; height: 1080px; overflow: hidden; background: var(--bg); }
#root { position: relative; width: 100%; height: 100%; overflow: hidden; color: var(--text); font-family: "Anek Latin"; font-variant-numeric: tabular-nums; }
.clip { position: absolute; inset: 0; }
.scene { background: var(--bg); overflow: hidden; }
h2, .huge { font-weight: 620; font-stretch: 86%; line-height: .96; letter-spacing: -.016em; }
.abs { position: absolute; }

/* subtitles */
.cap { top: auto; bottom: 44px; height: 74px; display: flex; justify-content: center; align-items: center; z-index: 50; }
.cap span { display: block; background: rgb(8 8 8 / .9); padding: 8px 26px 6px; border-radius: 10px; font-size: 42px; font-weight: 500; line-height: 1.35; white-space: nowrap; }

/* torch */
.wall { position: absolute; inset: 0; display: grid; grid-template-columns: repeat(9, 1fr); align-content: start; padding: 22px 26px; font-size: 40px; line-height: 69px; text-align: center; white-space: nowrap; }
.wall.dark { color: #303030; }
.wall.lit { background: radial-gradient(circle 270px at var(--x) var(--y), #343434, #1c1c1c); color: #fff; clip-path: circle(270px at var(--x) var(--y)); }
.wall.lit b { color: var(--miss); font-weight: 650; }
.ring { position: absolute; left: -270px; top: -270px; width: 540px; height: 540px; border-radius: 50%; border: 3px solid var(--text); }
.ring div { position: absolute; inset: 0; border-radius: 50%; display: flex; flex-direction: column; align-items: center; justify-content: center; text-align: center; background: radial-gradient(closest-side, rgb(13 13 13 / .97) 72%, transparent 92%); font-size: 34px; line-height: 1.3; opacity: 0; }
.ring strong { font-size: 62px; font-weight: 620; font-stretch: 86%; color: var(--miss); line-height: 1.15; }
.ring .ok strong { color: var(--text); }

/* sign-off sheet */
.sheet { left: 150px; top: 120px; width: 1050px; height: 760px; background: #f1f1ee; color: #161616; border-radius: 6px; padding: 64px 72px; }
.sheet h2 { font-size: 84px; }
.sheet dl { margin-top: 44px; font-size: 38px; }
.sheet dl div { display: flex; justify-content: space-between; border-top: 2px solid #c9c9c4; padding: 16px 0 12px; }
.sheet dd { font-weight: 650; }
.signline { position: absolute; left: 72px; right: 72px; bottom: 60px; border-top: 3px solid #161616; padding-top: 10px; font-size: 30px; color: #4a4a4a; }
.moon { width: 300px; height: 300px; border-radius: 50%; background: radial-gradient(circle at 68% 32%, var(--bg) 0 32%, var(--text) 33.2%); }

/* the month as dots */
.grid { position: absolute; left: 0; top: 0; width: 1680px; display: grid; grid-template-columns: repeat(27, 1fr); gap: 16px; }
.grid i { display: block; aspect-ratio: 1; border-radius: 50%; background: #dcdcdc; }
.scan { position: absolute; left: 0; top: -24px; width: 4px; height: 560px; background: var(--warn); }

.agent { position: absolute; left: 120px; right: 120px; height: 235px; border-top: 2px solid var(--line); padding-top: 34px; display: grid; grid-template-columns: 330px 1fr; }
.agent h2 { font-size: 74px; }
.track { display: grid; grid-template-columns: repeat(30, 1fr); gap: 11px; }
.track i { display: block; aspect-ratio: 1; border-radius: 50%; background: #dcdcdc; }
.agent p { margin-top: 22px; font-size: 42px; color: var(--quiet); }
.agent p b { color: var(--miss); font-weight: 620; }

/* real screens */
.win { position: absolute; left: 190px; top: 44px; width: 1540px; height: 900px; border: 2px solid #3a3a3a; border-radius: 16px; overflow: hidden; background: #0d0d0d; }
.chrome { position: absolute; z-index: 3; inset: 0 0 auto; height: 36px; background: #202020; border-bottom: 2px solid #333; display: flex; gap: 9px; align-items: center; padding-left: 16px; }
.chrome i { width: 12px; height: 12px; border-radius: 50%; background: #555; display: block; }
.view { position: absolute; left: 0; top: 36px; width: 1536px; height: 864px; overflow: hidden; }
.cam { position: absolute; left: 0; top: 0; width: 1536px; height: 864px; transform-origin: 0 0; }
.cam img { position: absolute; inset: 0; width: 1536px; height: 864px; display: block; }
.cursor { position: absolute; left: 0; top: 0; width: 40px; height: 48px; z-index: 5; }
.code { position: absolute; left: 330px; top: 270px; width: 1260px; border-radius: 14px; background: #171717; border: 2px solid #3a3a3a; padding: 40px 54px 44px; font: 400 40px/1.62 Consolas, monospace; color: #bdbdbd; white-space: pre; }
.code em { font-style: normal; color: #ffc555; }
.code .swap { display: inline-grid; }
.code .swap > span { grid-area: 1 / 1; display: block; }
.code b { color: var(--miss); font-weight: 400; }
.file { position: absolute; left: 0; top: 0; background: var(--text); color: #111; border-radius: 10px; padding: 14px 24px 10px; font-size: 34px; font-weight: 620; }
.result { position: absolute; inset: 0; padding: 270px 170px; }
.result .huge { font-size: 210px; }
.result p { font-size: 50px; margin-top: 44px; line-height: 1.3; max-width: 1500px; }
.said { color: var(--quiet); }

.truth { position: absolute; left: 150px; width: 1620px; font-size: 118px; font-weight: 620; font-stretch: 86%; line-height: 1; letter-spacing: -.016em; }
</style>
</head>
<body>
<div id="root" data-composition-id="main" data-start="0" data-width="1920" data-height="1080" data-duration="{{end}}">

  <section class="clip scene" id="s1" data-start="0" data-duration="18.4" data-track-index="0"><div class="abs" id="wallbox" style="inset:0">
    <div class="wall dark" data-layout-ignore></div><div class="wall lit" data-layout-ignore id="lit"></div>
    <div class="ring" id="ring">
      <div class="ok" id="r0"><strong>Matched.</strong>Confidence 1.00</div>
      <div id="r1"><strong>₹1,496.87 wrong</strong>Payment settled twice<span id="r1b">The agent said: matched.</span></div>
      <div id="r2"><strong>₹2,947.66 wrong</strong>Refund taken twice<span id="r2b">The agent said: matched.</span></div>
    </div></div>
  </section>

  <section class="clip scene" id="s2" data-start="18.2" data-duration="8.95" data-track-index="1">
    <div class="sheet abs" id="sheet"><h2>August 2026</h2>
      <dl><div><dt>Payments</dt><dd>214</dd></div><div><dt>The agent says</dt><dd>90.2% matched</dd></div><div><dt>Problems it missed</dt><dd>?</dd></div></dl>
      <div class="signline">Signature, head of finance</div></div>
    <h2 class="abs" id="ask" style="left:1270px;top:330px;width:560px;font-size:96px">Would you sign this?</h2>
    <div class="abs" id="disc" style="left:760px;top:240px;width:400px;height:400px;border-radius:50%;background:var(--bg)"></div>
    <div class="moon abs" id="moon" style="left:810px;top:290px"></div>
    <div class="abs huge" id="name" style="left:900px;top:392px;font-size:190px">BlindSpot</div>
  </section>

  <section class="clip scene" id="s3" data-start="26.95" data-duration="20.4" data-track-index="2">
    <div class="abs" style="left:120px;top:84px;width:1680px;height:270px">
      <h2 class="abs t" id="t1" style="font-size:150px">A surprise test.</h2>
      <h2 class="abs t" id="t2" style="font-size:150px">Copy the month.</h2>
      <h2 class="abs t" id="t3" style="font-size:150px">Hide 30 mistakes.</h2>
      <h2 class="abs t" id="t4" style="font-size:150px">Run the agent.</h2>
      <h2 class="abs t" id="t5" style="font-size:150px">It missed <span style="color:var(--miss)">15.</span></h2>
      <p class="abs" id="kinds" style="top:176px;font-size:46px;color:var(--quiet);white-space:nowrap"><span class="k" style="display:inline-block">Wrong fees.</span>&ensp;<span class="k" style="display:inline-block">Missing bank credits.</span>&ensp;<span class="k" style="display:inline-block">Refunds taken twice.</span></p>
    </div>
    <div class="abs" id="sheets" style="left:120px;top:400px;width:1680px;height:510px"><div class="grid" id="real"></div><div class="grid" id="copy"></div><div class="scan" id="scan"></div></div>
  </section>

  <section class="clip scene" id="s4" data-start="47.25" data-duration="16.6" data-track-index="3">
    <h2 class="abs" id="three" style="left:120px;top:70px;font-size:112px;white-space:nowrap">Three real agents.</h2>
    <h2 class="abs" id="three2" style="left:120px;top:70px;font-size:112px;white-space:nowrap">Three different blind spots.</h2>
    <div class="agent" id="A" style="top:226px"><h2>Agent A</h2><div><div class="track"></div><p>Caught 15 of 30. <b>Missed 15.</b></p></div></div>
    <div class="agent" id="B" style="top:461px"><h2>Agent B</h2><div><div class="track"></div><p>Caught 21 of 27. <b>Missed every wrong GST.</b></p></div></div>
    <div class="agent" id="C" style="top:696px"><h2>Agent C</h2><div><div class="track"></div><p>Caught 24 of 30. <b>Missed every absent bank credit.</b></p></div></div>
  </section>

  <section class="clip scene" id="s5" data-start="63.7" data-duration="15.65" data-track-index="4">
    <div class="win"><div class="chrome"><i></i><i></i><i></i></div><div class="view"><div class="cam" id="cam1">
      <img src="assets/shots/claim.png" alt=""><img id="im2" src="assets/shots/checked.png" alt=""><img id="im3" src="assets/shots/form.png" alt=""><img id="im4" src="assets/shots/reason.png" alt=""><img id="im5" src="assets/shots/resolved.png" alt="">
      <svg class="cursor" id="cur1" viewBox="0 0 20 24"><path d="M2 1l15 13h-7l4 8-3 1.500-4-8-5 5z" fill="#fff" stroke="#000" stroke-width="1.400"/></svg></div></div></div>
  </section>

  <section class="clip scene" id="s6" data-start="79.2" data-duration="14.45" data-track-index="5">
    <div class="win" id="win2"><div class="chrome"><i></i><i></i><i></i></div><div class="view"><div class="cam" id="cam2">
      <img src="assets/shots/try.png" alt=""><img id="im7" src="assets/shots/drop.png" alt=""><img id="im8" src="assets/shots/found.png" alt=""></div>
      <div class="file" id="file">records.json</div>
      <svg class="cursor" id="cur2" viewBox="0 0 20 24"><path d="M2 1l15 13h-7l4 8-3 1.500-4-8-5 5z" fill="#fff" stroke="#000" stroke-width="1.400"/></svg></div></div>
    <div class="abs" id="edit" style="inset:0;background:var(--bg)"><div class="code">{
  "id": <em>"order_RnufJZ4W8qM58v"</em>,
  "amount": <em>39715</em>,
  "status": <span class="swap"><span id="was"><em>"paid"</em>,</span><span id="now"><b>"not-paid"</b>,</span></span>
  "created_on": <em>"2026-08-01"</em>
}</div></div>
    <div class="abs" id="score1" style="inset:0;background:var(--bg)"><div class="result"><div class="huge">1 of 2 found</div><p><span style="color:var(--miss)">Missed.</span> <span class="said">Our checks said nothing about this record.</span></p></div></div>
    <div class="abs" id="score2" style="inset:0;background:var(--bg)"><div class="result"><div class="huge">2 of 2 found</div><p><span style="color:var(--good)">Found.</span> <span class="said">The customer paid in full, but the order is marked not-paid.</span></p></div></div>
  </section>

  <section class="clip scene" id="s7" data-start="93.5" data-duration="13.75" data-track-index="6">
    <div class="truth" id="h0" style="top:400px">A few honest things.</div>
    <div class="truth" id="h1" style="top:210px">No AI decides. Fixed rules do.</div>
    <div class="truth" id="h2" style="top:400px">It looks for 16 kinds of mistakes, not every mistake.</div>
    <div class="truth" id="h3" style="top:708px;color:var(--warn)">A clean result isn’t clean books.</div>
  </section>

  <section class="clip scene" id="s8" data-start="107.1" data-duration="9.9" data-track-index="7">
    <div class="wall dark" data-layout-ignore id="wall8"></div><div class="abs" style="inset:0;background:radial-gradient(ellipse 1300px 620px at 50% 46%, rgb(13 13 13 / .97) 55%, rgb(13 13 13 / .35))"></div>
    <div class="abs huge" id="end0" style="left:210px;top:330px;width:1500px;text-align:center;font-size:150px">Know where not to trust the machine.</div>
    <div class="abs" id="end1" style="left:260px;top:330px;width:1400px;display:flex;align-items:center;gap:44px;justify-content:center"><div class="moon" style="width:170px;height:170px;flex:none"></div><div class="huge" style="font-size:200px">BlindSpot</div></div>
    <div class="abs huge" id="end2" style="left:260px;top:250px;width:1400px;text-align:center;font-size:210px">Try to fool it.</div>
    <div class="abs" id="end3" style="left:260px;top:530px;width:1400px;text-align:center;font-size:52px;font-weight:550">dhaksin-kaarthick.github.io/blindspot</div>
    <div class="abs" id="end4" style="left:260px;top:640px;width:1400px;text-align:center;font-size:28px;color:var(--quiet)">Made-up records. Voice and music made with ElevenLabs.</div>
  </section>

{{captions}}
  <audio id="voice" src="assets/voice-mix.wav" data-start="0" data-duration="113.68" data-track-index="10" data-volume="1"></audio>
  {{music}}
</div>
<script id="records" type="application/json">{{records}}</script>
<script>
const { paid, missed } = JSON.parse(document.getElementById("records").textContent);
const $ = s => document.querySelector(s), $$ = s => [...document.querySelectorAll(s)];
const money = p => new Intl.NumberFormat("en-IN", { style: "currency", currency: "INR" }).format(p / 100);
const make = (tag, text = "", cls = "") => { const n = document.createElement(tag); n.textContent = text; n.className = cls; return n; };
const shuffled = (list, seed) => { const a = [...list]; for (let n = a.length - 1; n > 0; n--) { seed = seed * 16807 % 2147483647; const m = seed % (n + 1); [a[n], a[m]] = [a[m], a[n]]; } return a; };

// The wall: 135 of the 214 real amounts, with the two mistakes at known places (row, column).
const TWICE = [5, 6], REFUND = [9, 2], at = ([r, c]) => ({ x: 26 + (c + .5) * (1868 / 9), y: 22 + (r + .5) * 69 });
const rest = shuffled(paid, 3), cells = Array.from({ length: 135 }, (_, n) => n === TWICE[0] * 9 + TWICE[1] ? 149687 : n === REFUND[0] * 9 + REFUND[1] ? 294766 : rest[n]);
for (const w of $$(".wall")) w.append(...cells.map((v, n) => make(w.id === "lit" && (v === 149687 || v === 294766) ? "b" : "span", money(v))));
const bad = new Set(shuffled(Array.from({ length: 214 }, (_, n) => n), 11).slice(0, 30)), got = new Set([...bad].slice(0, 15));
$("#real").append(...Array.from({ length: 214 }, () => make("i")));
$("#copy").append(...Array.from({ length: 214 }, (_, n) => make("i", "", got.has(n) ? "bad got" : bad.has(n) ? "bad left" : "fine")));
for (const [id, total, miss] of [["A", 30, 15], ["B", 27, 6], ["C", 30, 6]]) $(`#${id} .track`).append(...Array.from({ length: total }, (_, n) => make("i", "", n >= total - miss ? "m" : "")));

const tl = gsap.timeline({ paused: true });
const show = (el, t, d = .35) => tl.fromTo(el, { opacity: 0 }, { opacity: 1, duration: d, ease: "power2.out" }, t);
const hide = (el, t, d = .25) => tl.to(el, { opacity: 0, duration: d, ease: "power1.in" }, t);
const rise = (el, t, y = 46, d = .55) => tl.fromTo(el, { opacity: 0, y }, { opacity: 1, y: 0, duration: d, ease: "power3.out" }, t);
const diamond = { backgroundColor: "#ff6596", borderRadius: "12%", rotation: 45, scale: .92 };
const round = { backgroundColor: "#dcdcdc", borderRadius: "50%", rotation: 0, scale: 1, boxShadow: "inset 0 0 0 5px rgba(93,219,165,0)" };

// 1. The torch
gsap.set("#lit", { "--x": "-300px", "--y": "560px" }); gsap.set("#ring", { x: -300, y: 560 });
const light = (p, t, d, ease = "sine.inOut") => { tl.to("#lit", { "--x": p.x + "px", "--y": p.y + "px", duration: d, ease }, t); tl.to("#ring", { x: p.x, y: p.y, duration: d, ease }, t); };
light({ x: 520, y: 330 }, .4, 2.2, "power2.out"); light({ x: 1420, y: 300 }, 2.7, 2.6); light({ x: 960, y: 620 }, 5.4, 2.4);
show("#r0", 8.7, .25); hide("#r0", 10.75);
light(at(TWICE), 10.9, 1.15, "power2.inOut"); show("#r1", 12.2, .3); hide("#r1", 13.75, .2);
light(at(REFUND), 13.8, 1.1, "power2.inOut"); show("#r2", 15.1, .3);
tl.fromTo(["#r1b", "#r2b"], { opacity: 0 }, { opacity: 0, duration: .01 }, 12); show("#r1b", 13, .25); show("#r2b", 16.3, .3);
tl.fromTo("#wallbox", { scale: 1, transformOrigin: `${at(REFUND).x}px ${at(REFUND).y}px` }, { scale: 1.16, duration: 3.2, ease: "power1.inOut" }, 15);

// 2. Would you sign?
tl.fromTo("#sheet", { y: 960, rotation: 3 }, { y: 0, rotation: -1.2, duration: .9, ease: "power3.out" }, 18.25);
rise("#ask", 20.4);
tl.fromTo("#disc", { scale: 0 }, { scale: 1, duration: .8, ease: "power3.out" }, 22.5);
tl.fromTo("#moon", { opacity: 0, x: 0, y: 0, scale: 1 }, { opacity: 1, duration: .5, ease: "power1.out" }, 24.75); hide("#disc", 25.1, .1);
tl.to("#moon", { x: -430, y: 58, scale: .82, duration: .75, ease: "power3.inOut" }, 24.75);
tl.to("#sheet", { y: 1080, duration: .7, ease: "power2.in" }, 24.55); hide("#ask", 24.55);
tl.fromTo("#name", { opacity: 0, x: -70 }, { opacity: 1, x: -170, duration: .7, ease: "power3.out" }, 25.25);

// 3. The test
gsap.set(".k", { opacity: 0 });
rise("#t1", 27.05, 60); hide("#t1", 28.75); rise("#t2", 28.95, 60); hide("#t2", 32.7); rise("#t3", 32.95, 60); hide("#t3", 39.45); rise("#t4", 39.7, 60); hide("#t4", 43.8); rise("#t5", 44.05, 60);
tl.fromTo("#real", { opacity: 1 }, { opacity: .2, duration: .6 }, 29.3).fromTo("#copy", { x: 0, y: 0 }, { x: 22, y: 22, duration: .9, ease: "power3.out" }, 29.3);
tl.fromTo("#copy .bad", round, { ...diamond, duration: .35, ease: "power2.out", stagger: { amount: 2, from: "random" } }, 33.4);
$$(".k").forEach((k, n) => rise(k, [35.45, 36.2, 37.7][n], 18, .35)); hide("#kinds", 39.45);
tl.fromTo("#scan", { opacity: 0, x: 0 }, { opacity: 1, duration: .15 }, 39.95).to("#scan", { x: 1700, duration: 3.5, ease: "none" }, 39.95).to("#scan", { opacity: 0, duration: .15 }, 43.45);
$$("#copy .got").forEach(n => { const col = [...n.parentNode.children].indexOf(n) % 27; tl.to(n, { backgroundColor: "rgba(93,219,165,0)", borderRadius: "50%", rotation: 0, scale: 1, boxShadow: "inset 0 0 0 5px rgba(93,219,165,1)", duration: .25 }, 39.95 + 3.5 * (22 + (col + .5) * 62.8) / 1700); });
tl.to("#real", { opacity: 0, duration: .4 }, 44).to("#copy .fine, #copy .got", { opacity: .16, duration: .5 }, 44.05).to("#copy .left", { scale: 1.12, duration: .5, ease: "back.out(2)", stagger: .025 }, 44.2);

// 4. Three agents
rise("#three", 47.4, 50); hide("#three", 60.85, .2); rise("#three2", 61.1, 30);
[["#A", 49.1, 51.6], ["#B", 49.35, 54.2], ["#C", 49.6, 57.8]].forEach(([id, t, turn]) => {
  tl.fromTo(id, { opacity: 0, x: 90 }, { opacity: 1, x: 0, duration: .6, ease: "power3.out" }, t);
  tl.fromTo(`${id} .m`, round, { ...diamond, duration: .35, stagger: id === "#A" ? .09 : .16, ease: "power2.out" }, turn); rise(`${id} p`, turn + .3, 16, .4);
});

// 5. The real month (css x, y on the captured page, then zoom)
const K = 1536 / 1440, look = (el, x, y, z, t, d, ease = "power2.inOut") => { const c = (v, half, full) => gsap.utils.clamp(-(full * z - full), 0, half - v * K * z); tl.to(el, { x: c(x, 768, 1536), y: c(y, 432, 864), scale: z, duration: d, ease }, t); };
const point = (el, x, y, t, d) => tl.to(el, { x: x * K, y: y * K, duration: d, ease: "power2.inOut" }, t);
gsap.set("#cam1", { x: 0, y: 0, scale: 1 }); gsap.set("#im2, #im3, #im4, #im5, #cur1", { opacity: 0 });
rise("#s5 .win", 63.75, 60, .6);
look("#cam1", 330, 600, 1.75, 65.6, 1.3); show("#im2", 69.05, .5); look("#cam1", 640, 200, 1.18, 71.4, 1.2);
show("#im3", 75.1, .3); look("#cam1", 960, 300, 1.45, 75.1, .7);
tl.fromTo("#cur1", { x: 900 * K, y: 520 * K, opacity: 0 }, { opacity: 1, duration: .2 }, 75.4); point("#cur1", 760, 362, 75.5, .7); show("#im4", 76.5, .15); point("#cur1", 1268, 366, 77, .8); show("#im5", 78, .2); hide("#cur1", 78.05, .15);

// 6. Try it yourself
gsap.set("#cam2", { x: 0, y: 0, scale: 1 }); gsap.set("#im7, #im8, #file, #edit, #score1, #score2, #now", { opacity: 0 });
rise("#win2", 79.25, 60, .6);
tl.fromTo("#cur2", { x: 1100, y: 640 }, { x: 1000, y: 600, duration: .8 }, 79.8); show("#im7", 80.9, .3); look("#cam2", 558, 470, 1.5, 80.9, .8); tl.to("#cur2", { x: 775, y: 436, duration: .8, ease: "power2.inOut" }, 81);
tl.to("#cur2", { scale: .82, duration: .1, yoyo: true, repeat: 1 }, 81.95);
show("#edit", 82.45, .2); hide("#was", 82.95, .1); hide("#edit", 83.65, .2);
tl.to("#now", { opacity: 1, duration: .08 }, 83.02);
look("#cam2", 888, 628, 1.5, 83.45, .1);
tl.fromTo("#file", { x: 1290, y: 760, rotation: 0 }, { x: 660, y: 540, rotation: -3, duration: .9, ease: "power2.inOut" }, 83.75); show("#file", 83.7, .1); tl.to("#cur2", { x: 1420, y: 792, duration: .05 }, 83.4).to("#cur2", { x: 790, y: 574, duration: .9, ease: "power2.inOut" }, 83.75);
hide("#file", 84.75, .15); show("#im8", 84.85, .3); look("#cam2", 640, 330, 1.18, 84.8, .3); hide("#cur2", 84.9, .15);
show("#edit", 86.35, .25); tl.fromTo("#edit .code", { scale: 1 }, { scale: 1.08, duration: 2.3, ease: "power1.out" }, 86.35);
show("#score1", 88.85, .15); tl.fromTo("#score1 .result", { y: 30 }, { y: 0, duration: .5, ease: "power3.out" }, 88.85);
show("#score2", 91.2, .15); tl.fromTo("#score2 .result", { y: 30 }, { y: 0, duration: .5, ease: "power3.out" }, 91.2);

// 7. The honest part
rise("#h0", 93.75); hide("#h0", 95.9); rise("#h1", 96.15); rise("#h2", 99.5); rise("#h3", 104.2);
tl.to("#h1", { opacity: .4, duration: .4 }, 99.4).to("#h1, #h2", { opacity: .4, duration: .4 }, 104.1);

// 8. Close
tl.fromTo("#wall8", { y: 0 }, { y: -70, duration: 9.9, ease: "none" }, 107.1);
rise("#end0", 107.5, 40); hide("#end0", 110.05); rise("#end1", 110.3, 40); hide("#end1", 111.85, .2); rise("#end2", 112.0, 50); rise("#end3", 113.3, 24); show("#end4", 114, .5);
window.__timelines["main"] = tl;
</script>
</body>
</html>
