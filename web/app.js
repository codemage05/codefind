import {search, readSymbol} from "./client.js";

const get = id => document.getElementById(id);
const paths = {
  logo: "M7 6 1.5 12 7 18 M17 6l5.5 6-5.5 6 M14.5 3l-5 18",
  repo: "M5 20V5a2 2 0 0 1 2-2h12v14H7a2 2 0 0 0 0 4h12v-4 M9 3v7l2-1.5 2 1.5V3",
  search: "M17 10a7.5 7.5 0 1 1-15 0 7.5 7.5 0 1 1 15 0 M15 15.5 21 22",
  x: "M6 6l12 12M6 18 18 6",
  enter: "M20 5v10H4m5-5-5 5 5 5",
  book: "M12 6Q7 3 2 5v14q5-2 10 1 5-3 10-1V5Q17 3 12 6v14",
  sun: "M17 12a5 5 0 1 1-10 0 5 5 0 1 1 10 0 M12 1v2m0 18v2M1 12h2m18 0h2M4 4l1.5 1.5m13 13L20 20M4 20l1.5-1.5m13-13L20 4",
  moon: "M20 15A9 9 0 0 1 9 3a9.2 9.2 0 1 0 11 12Z",
  clock: "M21 12a9 9 0 1 1-18 0 9 9 0 1 1 18 0 M12 7v5l3 2",
  copy: "M10 9h10v12H9V9z M15 6V3H4v12h2",
  expand: "M4 9V4h5m6 0h5v5m0 6v5h-5m-6 0H4v-5",
  shrink: "M9 4v5H4m16 0h-5V4M4 15h5v5m6 0v-5h5",
  link: "M10 14l4-4m-7 1-2 2a4 4 0 0 0 6 6l2-2M11 7l2-2a4 4 0 0 1 6 6l-2 2",
  database: "M21 5a9 3 0 1 1-18 0 9 3 0 1 1 18 0 M3 5v14a9 3 0 0 0 18 0V5M3 12a9 3 0 0 0 18 0"
};
function icon(name) {
  if (name === "python") {
    return '<svg viewBox="0 0 24 24"><path fill="#5ba5dc" d="M6 7V4Q6 1 12 1T18 4V9Q18 12 15 12H8Q5 12 5 16V18H4Q1 18 1 12T4 7H12V6H6Z"/><path fill="#ffd34f" d="M18 17V20Q18 23 12 23T6 20V16Q6 13 9 13H16Q19 13 19 9V7H20Q23 7 23 12T20 17H12V18H18Z"/><circle fill="white" cx="9" cy="4" r="1"/><circle fill="white" cx="15" cy="20" r="1"/></svg>';
  }
  return `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-linecap="round" stroke-linejoin="round" stroke-width="${name === "logo" ? 2.4 : 1.7}" aria-hidden="true"><path d="${paths[name]}"/></svg>`;
}
document.querySelectorAll("[data-icon]").forEach(el => el.innerHTML = icon(el.dataset.icon));

const canvas = document.querySelector("canvas");
function waves() {
  const width = canvas.clientWidth, height = canvas.clientHeight;
  const scale = Math.min(devicePixelRatio, 2);
  canvas.width = width * scale;
  canvas.height = height * scale;
  const ctx = canvas.getContext("2d");
  ctx.scale(scale, scale);
  const color = getComputedStyle(document.documentElement).getPropertyValue("--mint").trim();
  const fade = ctx.createLinearGradient(0, 0, width, 0);
  for (const point of [0, .34, .66, 1]) fade.addColorStop(point, color + (point === 0 || point === 1 ? "55" : "00"));
  ctx.strokeStyle = fade;
  ctx.lineWidth = .8;
  for (let i = 0; i < 32; i++) {
    ctx.beginPath();
    for (let x = 0; x <= width; x += 3) {
      const t = x / width;
      const y = .47 + .19 * Math.sin(t * 12 + i * .061) + .08 * Math.sin(t * 22 - i * .045);
      ctx.lineTo(x, height * (y + (i - 16) * .012));
    }
    ctx.stroke();
  }
}
new ResizeObserver(waves).observe(canvas);
function theme(light) {
  document.documentElement.dataset.theme = light ? "light" : "dark";
  get("theme").innerHTML = icon(light ? "moon" : "sun");
  waves();
}
theme(localStorage.getItem("codefind-theme") === "light");
get("theme").onclick = () => {
  theme(document.documentElement.dataset.theme !== "light");
  localStorage.setItem("codefind-theme", document.documentElement.dataset.theme);
};

function element(tag, className, text) {
  const node = document.createElement(tag);
  node.className = className;
  node.textContent = text;
  return node;
}
function renderSource(lines, start) {
  const listing = element("div", "listing", "");
  const tokens = /(#.*)|("""[\s\S]*?"""|'''[\s\S]*?'''|"(?:\\.|[^"\\\n])*"|'(?:\\.|[^'\\\n])*')|\b(def|class|for|in|if|else|elif|return|try|except|as|with|yield|from|import|raise|and|or|not|is|while|pass|break|continue|finally|lambda|del)\b|\b(True|None|False|\d+)\b|(\w+)(?=\()|\b(self|kwargs)\b/g;
  const styles = ["comment", "str", "kw", "num", "fn", "arg"];
  let row, number = start;
  function newRow() {
    row = element("div", "row", "");
    row.append(element("span", "number", number++));
    listing.append(row);
  }
  newRow();
  function append(text, style) {
    text.split("\n").forEach((part, index) => {
      if (index) newRow();
      if (part) row.append(style ? element("span", style, part) : part);
    });
  }
  const full = lines.join("\n");
  let position = 0;
  for (const token of full.matchAll(tokens)) {
    append(full.slice(position, token.index));
    append(token[0], styles[token.slice(1).findIndex(Boolean)]);
    position = token.index + token[0].length;
  }
  append(full.slice(position));
  get("lines").replaceChildren(listing);
  get("lines").scrollTo(0, 0);
}

const input = get("query");
const results = get("results");
const viewer = get("viewer");
let latestRequest = 0, selection = null, copyText = "";
function showMessage(text) {
  get("message").textContent = text;
  get("message").hidden = !text;
  document.querySelector("aside").hidden = viewer.hidden = Boolean(text);
}
async function select(hit, button) {
  const request = ++latestRequest;
  selection = hit;
  for (const item of results.children) item.setAttribute("aria-pressed", item === button);
  get("file").textContent = hit.path;
  get("range").textContent = `L${hit.start}–${hit.end}`;
  get("upstream").hidden = true;
  get("lines").textContent = "Loading…";
  get("lineCount").textContent = "";
  get("copy").disabled = get("cite").disabled = true;
  try {
    const {lines} = await readSymbol(hit.id);
    if (request !== latestRequest) return;
    get("upstream").href = hit.url;
    get("upstream").textContent = "GitHub ↗ " + hit.commit.slice(0, 7);
    get("upstream").hidden = false;
    copyText = lines.join("\n");
    renderSource(lines, hit.start);
    get("lineCount").textContent = lines.length + (lines.length === 1 ? " line" : " lines");
    get("copy").disabled = get("cite").disabled = false;
  } catch {
    if (request === latestRequest) get("lines").textContent = "Source unavailable. Select the result to retry.";
  }
}
async function run() {
  const question = input.value.trim();
  const request = ++latestRequest;
  if (!/[\p{L}\p{N}]/u.test(question)) {
    showMessage("Enter a symbol name or keywords.");
    input.focus();
    return;
  }
  showMessage("Searching…");
  try {
    const {results: hits, ms} = await search(question);
    if (request !== latestRequest) return;
    if (!hits.length) return showMessage("No matches. Try fewer words or search for a Python function name.");
    showMessage("");
    get("count").textContent = hits.length;
    get("time").textContent = ms.toFixed(2) + " ms";
    results.replaceChildren();
    for (const hit of hits) {
      const button = element("button", "result", "");
      const details = element("span", "details", "");
      details.append(element("span", "name", hit.name), element("span", "location", `${hit.path} · ${hit.start}–${hit.end}`));
      const kind = element("span", "kind " + hit.kind, hit.kind[0].toUpperCase());
      kind.title = hit.kind;
      kind.setAttribute("aria-label", hit.kind);
      button.append(kind, details);
      button.onclick = () => select(hit, button);
      results.append(button);
    }
    results.scrollLeft = 0;
    select(hits[0], results.firstChild);
    const url = new URL(location.href);
    url.searchParams.set("q", question);
    history.replaceState(null, "", url);
  } catch {
    if (request === latestRequest) showMessage("Search unavailable. Check your connection and try again.");
  }
}

let noticeTimer;
async function copy(text, label) {
  try {
    await navigator.clipboard.writeText(text);
    get("notice").textContent = label + " copied";
  } catch {
    get("notice").textContent = "Clipboard unavailable. Select and copy the text manually.";
  }
  clearTimeout(noticeTimer);
  noticeTimer = setTimeout(() => get("notice").textContent = "", 2000);
}
get("copy").onclick = () => copy(copyText, "Code");
get("cite").onclick = () => copy(`[${selection.name} | ${selection.path}:${selection.start}-${selection.end} @ ${selection.commit.slice(0,12)}](${selection.url})`, "Citation");
get("guide").onclick = () => get("guideTitle").closest("dialog").showModal();
get("close").onclick = () => document.querySelector("dialog").close();
function expand(on) {
  viewer.classList.toggle("expanded", on);
  const control = get("expand");
  control.innerHTML = icon(on ? "shrink" : "expand");
  control.title = on ? "Restore code" : "Expand code";
  control.setAttribute("aria-label", control.title);
  for (const el of document.querySelectorAll("header,.hero,aside")) el.inert = on;
}
get("expand").onclick = () => expand(!viewer.classList.contains("expanded"));
document.onkeydown = event => {
  if (document.querySelector("dialog").open) return;
  if (event.key === "Escape") expand(false);
  if (event.key === "/" && event.target !== input) {
    event.preventDefault();
    expand(false);
    input.focus();
    input.select();
  }
};
get("clear").onclick = () => { input.value = ""; input.focus(); };
document.querySelector("form").onsubmit = event => { event.preventDefault(); run(); };
for (const button of document.querySelectorAll(".examples button")) {
  button.onclick = () => { input.value = button.textContent; run(); };
}
input.value = new URLSearchParams(location.search).get("q")?.slice(0,300) || "dispatch_hook";
run();
