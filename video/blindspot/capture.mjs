// Takes real screens of a running BlindSpot server. Usage: node capture.mjs http://127.0.0.1:8330
import { spawn } from "node:child_process"; import { writeFileSync, mkdtempSync } from "node:fs"; import { tmpdir } from "node:os"; import { join } from "node:path";
const base = process.argv[2], wait = ms => new Promise(r => setTimeout(r, ms));
const chrome = spawn("C:/Program Files/Google/Chrome/Application/chrome.exe", ["--headless=new", "--remote-debugging-port=9377", "--hide-scrollbars", `--user-data-dir=${mkdtempSync(join(tmpdir(), "bs-"))}`, "about:blank"]);
let page; for (let n = 0; n < 40 && !page; n++) { await wait(250); try { page = (await (await fetch("http://127.0.0.1:9377/json")).json()).find(t => t.type === "page"); } catch {} }
const ws = new WebSocket(page.webSocketDebuggerUrl); await new Promise(r => ws.onopen = r);
let id = 0; const open = new Map(); ws.onmessage = m => { const d = JSON.parse(m.data); if (open.has(d.id)) { open.get(d.id)(d); open.delete(d.id); } };
const send = (method, params = {}) => new Promise(r => { open.set(++id, r); ws.send(JSON.stringify({ id, method, params })); });
const run = async code => { const r = await send("Runtime.evaluate", { expression: `(async()=>{const w=ms=>new Promise(r=>setTimeout(r,ms));${code}})()`, awaitPromise: true, returnByValue: true }); if (r.result.exceptionDetails) console.log("ERR", r.result.exceptionDetails.exception?.description); return r.result.result?.value; };
const shot = async name => { const r = await send("Page.captureScreenshot", { format: "png" }); writeFileSync(`assets/shots/${name}.png`, Buffer.from(r.result.data, "base64")); console.log(name); };
const go = async url => { await send("Page.navigate", { url: base + url }); await wait(1800); await run("document.documentElement.style.scrollBehavior='auto'; await document.fonts.ready"); };
await send("Emulation.setDeviceMetricsOverride", { width: 1440, height: 810, deviceScaleFactor: 2, mobile: false });
const box = sel => run(`const b=document.querySelector(${JSON.stringify(sel)}).getBoundingClientRect(); return [b.x,b.y,b.width,b.height].map(Math.round)`);
await go("/results.html");
await run("document.querySelectorAll('.month-top .switch button')[0].click(); await w(1500)"); await shot("claim"); console.log("roll", await box(".roll"));
await run("document.querySelectorAll('.month-top .switch button')[1].click(); await w(2500)"); await shot("checked");
await run("document.querySelector('#check').scrollIntoView(); scrollBy(0,-90); await w(300)"); await shot("open"); console.log("resolve", await box("#items .act"));
await run("document.querySelector('#items .act').click(); await w(300)"); console.log("input", await box("#items input"), "submit", await box("#items form .act")); await shot("form");
await run("document.querySelector('#items input').value='Razorpay paid the difference on 3 September'; document.querySelector('#items input').blur(); await w(200)"); await shot("reason");
await run("document.querySelector('#items form').requestSubmit(); await w(900); document.activeElement.blur(); document.querySelector('#check').scrollIntoView(); scrollBy(0,-90); await w(300)"); await shot("resolved");
await go("/try.html"); await shot("try");
await run("document.querySelector('#yours').scrollIntoView(); scrollBy(0,-70); await w(300)"); await shot("drop"); console.log("sample", await box("#sample"), "drop", await box(".drop"));
await run(`const b=await (await fetch('records.json')).text(); const t=new DataTransfer(); t.items.add(new File([b.replace('"amount": 2127418','"amount": 20127418').replace('"status": "paid"','"status": "not-paid"')],'records.json')); const f=document.getElementById('file'); f.files=t.files; f.dispatchEvent(new Event('change',{bubbles:true})); await w(2200)`); await shot("found");
await run("document.querySelector('#check').scrollIntoView(); scrollBy(0,-90); await w(300)"); await shot("found-list");
ws.close(); chrome.kill(); process.exit(0);
