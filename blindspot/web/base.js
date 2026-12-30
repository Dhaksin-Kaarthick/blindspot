"use strict";
// Shared by the results page and the upload page.
const saved = JSON.parse(document.getElementById("data").textContent);  // null: a BlindSpot server is answering
let timer = 0;

const still = matchMedia("(prefers-reduced-motion: reduce)").matches;
const $ = id => document.getElementById(id);

// Every value from a result goes through textContent, never through markup.
function el(tag, props = {}, ...kids) {
  const node = document.createElement(tag);
  for (const [key, value] of Object.entries(props)) {
    if (key === "text") node.textContent = value;
    else if (key.startsWith("on")) node.addEventListener(key.slice(2), value);
    else node.setAttribute(key, value);
  }
  node.append(...kids.filter(k => k !== null));
  return node;
}
const money = paise => new Intl.NumberFormat("en-IN", { style: "currency", currency: "INR" }).format(paise / 100);
const percent = share => (share * 100).toFixed(1) + "%";
const agentName = id => id.replace(/_/g, " ").replace(/\b\w/g, c => c.toUpperCase());
const plural = (n, word) => `${n} ${word}${n === 1 ? "" : "s"}`;
const curly = text => text.replace(/'/g, "\u2019");
const block = (props, title, lead, ...kids) => el("section", props, el("div", { class: "head" }, el("h2", { text: curly(title) }), lead ? el("p", { class: "lead", text: curly(lead) }) : null), el("div", { class: "body" }, ...kids));

function summaryOfMine({ name, result: r }) {
  return r.items.length ? `We found ${plural(r.items.length, "problem")} in ${name}. Enter your list below to see what we missed.`
    : `We found none of the ${r.types} error types we look for in ${name}. If you hid something, we missed it. Enter your list below.`;
}

function toggle(label, options, now, choose) {
  const node = el("div", { class: "switch", role: "group", "aria-label": label }, el("span", { class: "pill" }),
    ...options.map(([key, text]) => el("button", { type: "button", "data-key": key, text, onclick: () => choose(key) })));
  node.set = key => {
    for (const b of node.querySelectorAll("button")) b.setAttribute("aria-pressed", String(b.dataset.key === String(key)));
    const on = node.querySelector('[aria-pressed="true"]');
    node.style.setProperty("--w", `${on.offsetWidth}px`); node.style.setProperty("--x", `${on.offsetLeft}px`);
  };
  requestAnimationFrame(() => node.set(node.now ?? now));
  document.fonts?.ready.then(() => node.isConnected && node.set(node.querySelector('[aria-pressed="true"]')?.dataset.key ?? now));
  return node;
}

// Digits roll to their new value; screen readers get the plain number.
function roll(node, text) {
  node.setAttribute("aria-label", text);
  if (node.childElementCount !== text.length) node.replaceChildren(...[...text].map(c => /\d/.test(c)
    ? el("span", { class: "col", style: "--v:0" }, ...Array.from({ length: 10 }, (_, d) => el("b", { text: d }))) : el("span", { text: c })));
  requestAnimationFrame(() => [...text].forEach((c, n) => /\d/.test(c) && node.children[n].style.setProperty("--v", c)));
}

function month(r) {
  const total = r.payments, own = r.dots;  // own: an upload has our counts and no agent's
  if (own ? !total : r.match_rate.agent === null) return null;
  const said = own ? total - own.waiting : Math.round(r.match_rate.agent * total), sure = own ? own.matched : Math.round(r.match_rate.checked * total);
  const kinds = Array.from({ length: total }, (_, n) => n < total - said ? own ? "waiting" : "warned" : n < total - sure ? "doubt" : "");
  // The result holds counts, not positions, so the dots are placed by a fixed shuffle.
  for (let n = total - 1, seed = 7; n > 0; n--) { seed = (seed * 16807) % 2147483647; const m = seed % (n + 1); [kinds[n], kinds[m]] = [kinds[m], kinds[n]]; }
  let order = 0;
  const across = shape => Math.max(6, Math.round(Math.sqrt(total * shape)));  // columns for a block that much wider than tall
  const number = el("span", { class: "roll", role: "img" }), caption = el("span", { class: "lead" });
  const key = (kind, count, text) => el("li", {}, el("span", { class: `dot ${kind}` }), el("span", {}, el("b", { text: count }), ` ${text}`));
  const views = own ? null : toggle("Whose view of the month", [["agent", `What ${agentName(r.agent)} says`], ["ours", "What we found"]], "agent", view => { clearTimeout(timer); show(view); });
  const box = el("div", { id: "month" },
    el("div", { class: "month-top" }, el("div", {}, el("div", { class: "big" }, number), caption), views),
    el("div", { class: total > 600 ? "dots many" : "dots", "aria-hidden": "true", style: `--cols:${across(8.6)};--cols-m:${across(3.4)};--cols-s:${across(1.5)}` }, ...kinds.map(kind => el("i", { class: kind, style: `--d:${kind === "doubt" ? Math.min(order++, 40) : 0}` }))),
    el("ul", { class: "legend" }, key("", sure, "matched all the way to the bank"),
      own ? total > said ? key("waiting", total - said, "not in the bank yet") : null : key("warned", total - said, "the agent warned about"),
      said > sure ? key("doubt", said - sure, own ? "touched by a problem we found" : "it called matched, but we couldn\u2019t confirm") : null));
  if (own) {
    box.start = play => {
      clearTimeout(timer);
      const land = () => { box.classList.toggle("ours", said > sure); roll(number, percent(sure / total)); };
      caption.textContent = `of ${plural(total, "payment")} matched all the way to the bank`;
      if (play && !still) { roll(number, percent(said / total)); timer = setTimeout(land, 700); } else land();
    };
    return box;
  }
  const show = view => {
    views.now = view; views.set(view);
    box.classList.toggle("ours", view === "ours");
    roll(number, percent(view === "ours" ? r.match_rate.checked : r.match_rate.agent));
    caption.textContent = view === "ours" && said > sure ? `of ${plural(total, "payment")} really matched, not the ${percent(r.match_rate.agent)} it claimed` : `of ${plural(total, "payment")} matched${view === "ours" ? ", as it said" : ", it says"}`;
  };
  box.start = play => { clearTimeout(timer); show(play && !still ? "agent" : "ours"); if (play && !still) timer = setTimeout(() => show("ours"), 1500); };
  return box;
}

function itemRow(r, item, resolve = null) {
  const who = !r.agent ? item.title : item.agent_missed === null ? "Found by our own checks" : item.agent_missed ? `${agentName(r.agent)} missed this` : `${agentName(r.agent)} reported this`;
  const row = el("li", { class: item.resolution ? "done" : "" }, el("span", { class: "amount", text: money(item.amount) }),
    el("div", {}, el("div", { class: "message", text: item.message }),
      el("div", { class: item.agent_missed ? "missed-note" : "note", text: who }),
      item.agent_said ? el("div", { class: "note", text: `It said${r.reworded ? ", in our words" : ""}: ${item.agent_said}` }) : null,
      el("div", { class: "note", text: item.record_id }),
      item.resolution ? el("div", { text: `Resolved: ${item.resolution}` }) : null));
  if (resolve && !item.resolution) {
    const button = el("button", { class: "act", type: "button", text: "Resolve", "aria-label": `Resolve ${item.record_id}` });
    button.addEventListener("click", () => { button.hidden = true; row.append(resolve(r, item)); row.querySelector("input").focus(); });
    row.append(button);
  }
  return row;
}

// The decision, the month and the problems of an uploaded file, on whichever page is open.
function drawMine(mine, fresh) {
  const r = mine.result, dots = month(r);
  decide(r);
  $("sum").textContent = curly(summaryOfMine(mine));
  mine.list ??= listForm(mine);  // kept, so a half-written list survives a look at something else
  $("parts").replaceChildren(...[dots,
    r.items.length ? block({ id: "check" }, "What we found", "These are BlindSpot's own checks. No agent was involved.", el("ul", { id: "items", class: "rows" }, ...r.items.map(i => itemRow(r, i)))) : null,
    mine.list,
    r.gaps.length ? block({}, "What we couldn't check", null, el("ul", { class: "rules" }, ...r.gaps.map(g => el("li", { text: g })))) : null].filter(Boolean));
  dots?.start(fresh);
}

function decide(r) {
  const word = r.decision.charAt(0) + r.decision.slice(1).toLowerCase();
  clearTimeout(timer);
  document.body.dataset.decision = r.decision;
  $("decision").textContent = curly(r.why ? word : /limits/i.test(word) ? `Sign ${r.month}, with limits` : `${word} ${r.month}`);
}

// An upload stays in this tab, so a reload or a move to the other page keeps it.
function keepMine(mine) {
  try { sessionStorage.setItem("mine", JSON.stringify({ name: mine.name, text: mine.text, result: mine.result })); }
  catch { sessionStorage.removeItem("mine"); }  // too big to keep
}
function loadMine() {
  try { return JSON.parse(sessionStorage.getItem("mine")); } catch { return null; }
}

// The hosted page has no server, so it runs the same Python checks here, in the visitor's browser.
const PYODIDE = "https://cdn.jsdelivr.net/pyodide/v314.0.8/full/";
let checker = null;
function startChecker() {
  return checker ??= (async () => {
    await new Promise((done, fail) => document.head.append(el("script", { src: `${PYODIDE}pyodide.js`, crossorigin: "anonymous",
      integrity: "sha384-0Tw0jFeRF+UzB1HbzjzDi5ZNMyMclQPHmYkEquv9V+lAj/rZBHxu1c35Uq28kDPo", onload: done, onerror: fail })));
    const [python, code] = await Promise.all([loadPyodide({ indexURL: PYODIDE }), fetch("checker.zip")]);
    if (!code.ok) throw new Error("no checker.zip");
    python.unpackArchive(await code.arrayBuffer(), "zip");
    return python.pyimport("blindspot.upload");
  })().catch(() => { checker = null; throw new Error("The checker didn\u2019t load. Check your internet connection, then choose the file again."); });
}
const warmUp = () => { if (saved) startChecker().catch(() => {}); };  // while the person is still choosing a file

async function ask(text, mistakes) {
  let body, ok = true;
  if (saved) {
    const python = await startChecker();
    try { body = JSON.parse(mistakes ? python.answer(text, JSON.stringify(mistakes)) : python.answer(text)); }
    catch { checker = null; throw new Error("Something went wrong while checking. Try again."); }
  } else {
    const sent = mistakes ? { headers: { "content-type": "application/json" }, body: JSON.stringify({ text, mistakes }) } : { body: text };
    try { const answer = await fetch(mistakes ? "/api/score" : "/api/check", { method: "POST", ...sent }); ok = answer.ok; body = await answer.json().catch(() => ({})); }
    catch { throw new Error("The BlindSpot server is not answering. Start it again, then retry."); }
  }
  if (!ok || body.detail) throw new Error(typeof body.detail === "string" ? body.detail : "Something went wrong. Try again.");
  return body;
}

function listForm(owner) {
  const rows = el("div", { class: "mistakes" }), error = el("p", { class: "error", role: "alert" }), score = el("div");
  const number = () => [...rows.children].forEach((row, n) => { row.querySelector("legend").textContent = `Mistake ${n + 1}`; });
  const add = () => {
    const row = el("fieldset", {}, el("legend"),
      el("label", { text: "Id of the record you changed" }, el("input", { name: "id", autocomplete: "off", spellcheck: "false", placeholder: "pay_, order_, bnk_ \u2026" })),
      el("label", { text: "What you changed" }, el("input", { name: "note", autocomplete: "off" })),
      el("button", { class: "act", type: "button", text: "Remove", onclick: () => { const next = row.nextElementSibling || row.previousElementSibling; row.remove(); number(); (next ? next.querySelector("input") : more).focus(); } }));
    rows.append(row); number();
    return row;
  };
  const more = el("button", { class: "act", type: "button", text: "Add another", onclick: () => add().querySelector("input").focus() });
  for (let n = 0; n < 5; n++) add();
  const form = el("form", { onsubmit: async event => {
    event.preventDefault();
    error.textContent = "";
    const mistakes = [...rows.children].map(row => ({ id: row.querySelector("[name=id]").value.trim(), note: row.querySelector("[name=note]").value.trim() })).filter(m => m.id || m.note);
    try { showScore(score, await ask(owner.text, mistakes)); }
    catch (problem) { error.textContent = problem.message; }
  } }, rows, more, el("button", { class: "act main", text: "Score it" }), error);
  return el("div", {}, block({}, "What did you hide?", "One row for each mistake. Leave spare rows empty, and we'll score ourselves against your list.", form), score);
}

function showScore(place, r) {
  const total = el("p", { class: "score" }), plain = el("p", { class: "tally", "aria-live": "polite" }), found = r.mistakes.map(m => Boolean(m.item));
  const count = () => {
    const caught = found.filter(Boolean).length, missed = r.hidden - caught;
    total.textContent = `${caught} of ${r.hidden} found`;
    plain.textContent = `You hid ${plural(r.hidden, "mistake")}. ${!missed ? "Our checks caught them all." : !caught ? "Our checks caught none, so you fooled us." : `Our checks caught ${caught} and missed ${missed}.`}`;
  };
  const rows = r.mistakes.map((m, n) => {
    const verdict = el("span"), button = el("button", { class: "act", type: "button", onclick: () => { found[n] = !found[n]; show(); count(); } });
    const show = () => {
      verdict.textContent = found[n] ? "Found" : "Missed"; verdict.className = found[n] ? "verdict" : "verdict no";
      button.textContent = found[n] ? "Count as missed" : "Count as found"; button.setAttribute("aria-label", `${button.textContent}: ${m.id}`);
    };
    show();
    return el("li", {}, verdict, el("div", {}, el("div", { class: "message", text: m.note || m.id }), m.note ? el("div", { class: "note", text: m.id }) : null,
      el("div", { text: m.item ? `We said: ${m.item.message}` : "Our checks said nothing about this record." })), button);
  });
  count();
  const box = block({}, "Your score", "Found means our checks raised that record. Missed means they didn't notice your change. If we raised it for the wrong reason, count it as missed.", total, plain, el("ul", { class: "rows" }, ...rows));
  const others = r.others.length ? block({}, "Also raised, but not on your list", "Either a side effect of one of your changes, something you forgot, or a false alarm.",
    el("ul", { class: "rows" }, ...r.others.map(i => itemRow({ agent: null }, i)))) : null;
  place.replaceChildren(...[box, others].filter(Boolean));
  const title = box.querySelector("h2");
  title.tabIndex = -1; title.focus({ preventScroll: true });
  box.scrollIntoView({ block: "start" });
}

addEventListener("resize", () => document.querySelectorAll(".switch").forEach(s => s.set(s.querySelector('[aria-pressed="true"]').dataset.key)));
