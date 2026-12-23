import { splitText, animate, stagger } from "/vendor/text-animation/animejs/anime.esm.min.js";
import { annotate } from "/vendor/text-animation/rough-notation/rough-notation.esm.js";
import { TextMorph } from "/vendor/text-animation/torph/dist/index.mjs";

const cue = JSON.parse(document.getElementById("cue-data").textContent);
const stage = document.querySelector("main");
const lead = document.getElementById("lead");
const hit = document.getElementById("hit");
const seconds = cue.seconds ?? 2;
const accent = CSS.supports("color", cue.accent) ? cue.accent : "#FFD54F";
const clamp = x => Math.min(1, Math.max(0, x));
stage.classList.add(cue.preset);
stage.classList.toggle("top", !!cue.top);
stage.style.setProperty("--accent", accent);
if (cue.font_family) stage.style.fontFamily = cue.font_family;
lead.textContent = cue.lead ?? "";
hit.textContent = cue.hit ?? "";
await document.fonts.ready;

// Fit both ends of a morph at the same point size.
function fit(element, values) {
  const size = parseFloat(getComputedStyle(element).fontSize);
  let width = 1;
  for (const value of values) {
    element.textContent = value;
    width = Math.max(width, element.offsetWidth);
  }
  element.style.fontSize = size * Math.min(1, 780 / width) + "px";
}

function emphasized(el, str) {
  if (!String(str).includes("[[")) return false;
  renderRichText(el, str);
  return !!el.querySelector(".hl");
}

function splitRichChars() {
  const chars = [];
  const segmenter = new Intl.Segmenter("ja");
  for (const node of [...hit.childNodes]) {
    const parent = document.createElement("span");
    if (node.nodeType === Node.ELEMENT_NODE) parent.setAttribute("class", node.className);
    for (const { segment } of segmenter.segment(node.textContent)) {
      const char = document.createElement("span");
      char.style.display = "inline-block";
      char.textContent = segment === " " ? "\u00a0" : segment;
      parent.append(char);
      chars.push(char);
    }
    node.replaceWith(parent);
  }
  return chars;
}

function kinetic() {
  let chars;
  if (hit.querySelector(".hl")) {
    chars = splitRichChars();
  } else {
    const split = splitText(hit, { chars: true, words: false, lines: false, accessible: false });
    split.resizeObserver.disconnect();
    chars = split.chars;
  }
  const pop = animate(chars, {
    autoplay: false, y: [54, 0], scale: [0.55, 1], opacity: [0, 1],
    ease: "outBack", duration: Math.min(460, seconds * 440),
    delay: stagger(Math.min(65, seconds * 380 / Math.max(1, chars.length)))
  });
  return t => pop.seek(t * 1000);
}

function rough() {
  // Seed the pen jitter once per document.
  let seed = 173;
  Math.random = () => (seed = seed * 16807 % 2147483647) / 2147483647;
  const mark = annotate(hit, {
    type: cue.annotation_type ?? "highlight", color: accent,
    animate: false, padding: 9, strokeWidth: 8, iterations: 2
  });
  mark.show();
  const paths = [...stage.querySelectorAll("svg path")].map(path => {
    const length = path.getTotalLength();
    path.style.strokeDasharray = String(length);
    return { path, length };
  });
  return t => {
    const progress = clamp(t / Math.min(1, seconds * .75));
    paths.forEach(({ path, length }, i) => {
      path.style.strokeDashoffset = length * (1 - clamp(progress * paths.length - i));
    });
  };
}

function morph() {
  lead.textContent = "";
  const source = cue.from_text ?? cue.lead;
  const target = cue.to_text ?? cue.hit;
  const plain = value => parseRichText(value).map(token => token.text).join("");
  const from = plain(source);
  const to = plain(target);
  fit(hit, [to, from]);
  const duration = Math.min(850, seconds * 500);
  const text = new TextMorph({ element: hit, duration, locale: "ja", respectReducedMotion: false });
  function highlightGlyphs(value) {
    const kinds = parseRichText(value).flatMap(({ kind, text }) => Array(text.length).fill(kind));
    let offset = 0;
    for (const item of hit.querySelectorAll("[torph-item]:not([torph-exiting])")) {
      const kind = kinds[offset];
      item.classList.remove("hl", "hl-accent", "hl-cool", "hl-warm", "hl-em");
      if (kind && kind !== "text") item.classList.add("hl", "hl-" + kind);
      offset += item.textContent.length;
    }
  }
  text.update(from);
  if (from !== source) highlightGlyphs(source);
  text.update(to);
  if (from !== source || to !== target) highlightGlyphs(target);
  clearTimeout(text.settling); // Retain the split DOM throughout offline capture.
  const animations = hit.getAnimations({ subtree: true });
  for (const animation of animations) {
    animation.pause();
    // Keep exiting glyphs available for backwards seeks.
    animation.onfinish = null;
    animation.effect.updateTiming({ fill: "both" });
  }
  return t => {
    const elapsed = (t - seconds * (cue.morph_at ?? .35)) * 1000;
    for (const animation of animations) {
      animation.currentTime = Math.max(0, Math.min(elapsed, animation.effect.getComputedTiming().endTime - .001));
    }
  };
}

export function parseRichText(input) {
  const str = String(input ?? "");
  const tokens = [];
  let cursor = 0;
  for (const match of str.matchAll(/\[\[(accent|em|cool|warm):([^\[\]]+)\]\]/gu)) {
    if (match.index > cursor) tokens.push({ kind: "text", text: str.slice(cursor, match.index) });
    tokens.push({ kind: match[1], text: match[2] });
    cursor = match.index + match[0].length;
  }
  if (cursor < str.length) tokens.push({ kind: "text", text: str.slice(cursor) });
  return tokens;
}

export function renderRichText(el, str) {
  el.replaceChildren();
  for (const { kind, text } of parseRichText(str)) {
    if (kind === "text") el.append(document.createTextNode(text));
    else {
      const span = document.createElement("span");
      span.setAttribute("class", "hl hl-" + kind);
      span.textContent = text;
      el.append(span);
    }
  }
}

function box(parent, name, value) {
  const el = document.createElement("div");
  el.setAttribute("class", name);
  if (value != null) renderRichText(el, value);
  parent.append(el);
  return el;
}

function svg(parent, name, attributes) {
  const el = document.createElementNS("http://www.w3.org/2000/svg", name);
  for (const [key, value] of Object.entries(attributes)) el.setAttribute(key, value);
  parent.append(el);
  return el;
}

function fitLine(el, limit) {
  if (el.offsetWidth > limit) {
    el.style.fontSize = parseFloat(getComputedStyle(el).fontSize) * limit / el.offsetWidth + "px";
  }
}

// Seek a paused Anime.js tween. Keep the stage's horizontal centering separate.
function entrance(properties, ease = "outCubic", duration = 620) {
  const tween = animate(stage, {
    autoplay: false, duration: Math.min(duration, seconds * 550),
    opacity: [0, 1], ease, ...properties
  });
  return t => tween.seek(t * 1000);
}

function subtitle() {
  const theme = ["cool_serif", "gothic_glow"].includes(cue.theme) ? cue.theme : "warm_serif";
  stage.classList.add(theme);
  for (const line of [lead, hit]) line.setAttribute("data-outline", line.textContent);
  return entrance({ y: [36, 0] }, "outQuad", 720);
}

function tag() {
  const cord = svg(stage, "svg", { class: "cord", viewBox: "0 0 100 340" });
  const brass = svg(cord, "linearGradient", { id: "brass", x2: "90%", y2: "100%" });
  ["#66391c", "#fff2ad", "#b87c2a", "#ffdb7a"].forEach((color, i) =>
    svg(brass, "stop", { offset: i / 3, "stop-color": color }));
  svg(cord, "circle", { cx: 50, cy: 305, r: 26, fill: "#52301c", stroke: "#835a2a", "stroke-width": 3 });
  svg(cord, "circle", { cx: 50, cy: 305, r: 18, fill: "none", stroke: "url(#brass)", "stroke-width": 13 });
  const strings = [];
  for (const [stroke, width] of [["#704126", 10], ["#edc58a", 5]]) {
    strings.push(svg(cord, "path", { stroke, "stroke-width": width, fill: "none" }));
  }
  const motion = { drop: 0, angle: 0 };
  const drop = animate(motion, {
    autoplay: false, drop: [-100, 0], ease: "outBack", duration: Math.min(820, seconds * 550)
  });
  const sway = animate(motion, {
    autoplay: false, angle: [6, -6], duration: seconds * 1000,
    ease: u => .5 - .5 * Math.cos(u * Math.PI * 3) * Math.exp(-2 * u)
  });
  return t => {
    drop.seek(t * 1000);
    sway.seek(t * 1000);
    stage.style.transform = "translateY(" + motion.drop + "px) rotate(" + motion.angle + "deg)";
    stage.style.opacity = clamp(t / Math.min(.24, seconds * .3));
    // Shorten the cord during the drop so the anchor stays at the top.
    const y = -motion.drop;
    for (const path of strings) path.setAttribute("d", `M44 ${y} L43 293 Q50 315 57 293 L56 ${y}`);
  };
}

function note() {
  if (cue.variant === "annotation") stage.classList.add("annotation");
  if (cue.variant === "pin") {
    const pin = svg(stage, "svg", { class: "pin", viewBox: "0 0 100 120" });
    svg(pin, "path", { d: "M50 55 L50 113", stroke: "#555161", "stroke-width": 7 });
    svg(pin, "path", { d: "M29 24 H71 L67 55 Q88 63 87 80 H13 Q12 63 33 55 Z", fill: "#b52832" });
    svg(pin, "ellipse", { cx: 50, cy: 26, rx: 33, ry: 20, fill: "#f14a40", stroke: "#9d242c", "stroke-width": 5 });
    svg(pin, "ellipse", { cx: 39, cy: 21, rx: 11, ry: 5, fill: "#ffcec1" });
  }
  const tilt = cue.variant === "annotation" ? 0 : -4;
  return entrance({ scale: [.68, 1], rotate: [tilt - 4, tilt] }, "outBack");
}

function badge() {
  if (cue.prefix != null) renderRichText(lead, cue.prefix);
  return entrance({ scale: [.78, 1] }, "outQuad", 480);
}

function burst() {
  const art = svg(stage, "svg", { class: "burst", viewBox: "0 0 800 500" });
  const points = Array.from({ length: 48 }, (_, i) => {
    const a = i * Math.PI / 24;
    const r = i % 2 ? .73 : i % 4 ? .91 : 1;
    return [400 + 382 * r * Math.cos(a), 250 + 232 * r * Math.sin(a)].join(",");
  });
  const shape = { points: points.join(" "), "stroke-linejoin": "round" };
  svg(art, "polygon", { ...shape, transform: "translate(0 9)", fill: "#101020",
    stroke: "#101020", "stroke-width": 27, opacity: .4 });
  svg(art, "polygon", { ...shape, fill: "var(--accent)", stroke: "var(--accent)", "stroke-width": 25 });
  svg(art, "polygon", { ...shape, fill: "#fffef4", stroke: "#151527", "stroke-width": 13 });
  fitLine(lead, 380);
  fitLine(hit, 480);
  return entrance({ scale: [.24, 1], rotate: [-9, -3] },
    u => 1 - (1-u) ** 4 * Math.cos(12*u), 760);
}

function verticalGradient(defs, id, stops) {
  const gradient = svg(defs, "linearGradient", { id, x2: 0, y2: 1 });
  for (const [offset, color] of stops) svg(gradient, "stop", { offset, "stop-color": color });
}

function counter() {
  if (cue.label != null) renderRichText(lead, cue.label);
  const start = Math.round(cue.start_value ?? 0);
  const end = Math.round(cue.end_value ?? 100);
  const count = Math.max(String(Math.max(Math.abs(start), Math.abs(end))).length,
    Math.min(16, Math.trunc(cue.digits ?? 1)));
  const row = box(stage, "drums");
  const sign = Math.min(start, end) < 0 ? box(row, "sign", "−") : null;
  const strips = [];
  for (let i = count - 1; i >= 0; i--) {
    if (i < count - 1 && i % 3 === 2) box(row, "comma", ",");
    const slot = svg(row, "svg", { class: "slot", viewBox: "0 0 96 126" });
    // Flat bands inside the SVG viewport avoid repaint-dependent clip/gradient diffs.
    svg(slot, "rect", { width: 96, height: 126, fill: "#121826" });
    svg(slot, "rect", { y: 18, width: 96, height: 45, fill: "#283142" });
    svg(slot, "rect", { y: 0, width: 96, height: 18, fill: "#080c15" });
    svg(slot, "rect", { y: 108, width: 96, height: 18, fill: "#080c15" });
    const digitsGroup = svg(slot, "g", { fill: "currentColor", "text-anchor": "middle" });
    const curr = svg(digitsGroup, "text", { x: 48, y: 109 });
    const next = svg(digitsGroup, "text", { x: 48, y: 235 });
    svg(slot, "rect", { y: 63, width: 96, height: 3, fill: "#000000", opacity: .6 });
    strips.push({ curr, next, place: 10 ** i });
  }
  if (cue.unit) box(row, "unit", cue.unit);
  return t => {
    const u = clamp(t / (seconds * .8));
    const value = start + (end - start) * u * u * (3 - 2*u);
    if (sign) sign.style.visibility = value < 0 ? "visible" : "hidden";
    const magnitude = Math.abs(value);
    for (const { curr, next, place } of strips) {
      // Higher drums only turn during the last unit before a carry.
      const d = Math.floor(magnitude / place) % 10;
      const frac = Math.max(0, magnitude % place - place + 1);
      const offset = Math.round(frac * 126);
      curr.textContent = String(d);
      curr.setAttribute("y", String(109 - offset));
      next.textContent = String((d + 1) % 10);
      next.setAttribute("y", String(235 - offset));
    }
  };
}

function thermometer() {
  const row = box(stage, "gauges");
  const fills = [];
  function tube(name, label, value, level) {
    const group = box(row, "gauge " + name);
    const track = svg(group, "svg", { class: "tube", viewBox: "0 0 50 298" });
    const defs = svg(track, "defs", {});
    verticalGradient(defs, name + "-mercury", [[0, "var(--tip)"], [1, "var(--base)"]]);
    const highlight = svg(defs, "radialGradient", { id: name + "-bulb", cx: .35, cy: .32 });
    svg(highlight, "stop", { offset: 0, "stop-color": "white" });
    svg(highlight, "stop", { offset: .5, "stop-color": "var(--base)" });
    const bore = { x: 6, y: 6, width: 38, height: 286, rx: 19 };
    svg(svg(defs, "clipPath", { id: name + "-bore" }), "rect", bore);
    const rim = { stroke: "#dae9ff", "stroke-width": 6 };
    svg(track, "rect", { x: 3, y: 3, width: 44, height: 292, rx: 22, fill: "#091125", ...rim });
    const fill = svg(track, "rect", {
      x: 6, width: 38, height: 0, fill: `url(#${name}-mercury)`, "clip-path": `url(#${name}-bore)`
    });
    for (let y = 20; y < 286; y += 26) {
      svg(track, "line", { x1: 57, x2: 76, y1: y, y2: y, stroke: "#d6edff", "stroke-width": 4 });
    }
    svg(track, "circle", { class: "bulb", cx: 25, cy: 289, r: 38, fill: `url(#${name}-bulb)`, ...rim });
    const readout = box(group, "readout");
    box(readout, "label", label);
    box(readout, "value", value);
    fills.push({ fill, level: clamp(level) });
  }
  tube("hot", cue.hot_label ?? "表面", cue.hot_value ?? "72℃", cue.hot_level ?? .85);
  if (cue.cold_label != null || cue.cold_value != null || cue.cold_level != null) {
    tube("cold", cue.cold_label ?? "中", cue.cold_value ?? "4℃", cue.cold_level ?? .18);
  }
  return t => {
    const u = clamp(t / (seconds * .75));
    for (const { fill, level } of fills) {
      const height = 286 * level * (1 - (1-u)**3);
      fill.setAttribute("y", 292 - height);
      fill.setAttribute("height", height);
    }
  };
}

function formula() {
  if (!lead.textContent) lead.textContent = "CPU COMPUTE";
  hit.replaceChildren();
  const lines = (cue.lines ?? String(cue.hit ?? "").split("\n")).map(line => box(hit, "equation", line));
  if (cue.result != null) lines.push(box(stage, "result", cue.result));
  const bar = box(box(stage, "track"), "progress");
  return t => {
    const u = clamp(t / (seconds * .85));
    lines.forEach((line, i) => {
      const p = clamp(u * (lines.length + 1) - i);
      line.style.opacity = p;
      line.style.left = 18 * (1-p) + "px";
    });
    bar.style.width = u * 100 + "%";
  };
}

const modern = { rich_subtitle: subtitle, prop_tag: tag, prop_note: note, prop_badge: badge,
  comic_burst: burst, odometer_counter: counter, thermometer_gauge: thermometer, cpu_formula: formula };
let seek;
if (Object.hasOwn(modern, cue.preset)) {
  stage.classList.add("modern");
  renderRichText(lead, cue.lead);
  renderRichText(hit, cue.hit);
  seek = modern[cue.preset]();
  await document.fonts.ready;
  fitLine(lead, 640);
  fitLine(hit, 720);
  // Bound the entire assembly too, including extra rows, units and decoration.
  const limit = stage.classList.contains("annotation") ? 480 : 804;
  stage.style.zoom = Math.min(1, limit / stage.offsetWidth, 1200 / stage.offsetHeight);
} else {
  if (emphasized(lead, cue.lead)) fitLine(lead, 780);
  else fit(lead, [lead.textContent]);
  if (emphasized(hit, cue.hit)) fitLine(hit, 780);
  else fit(hit, [hit.textContent]);
  seek = { anime_kinetic: kinetic, rough_highlight: rough, torph_morph: morph }[cue.preset]();
}
window.__celRenderAt = t => { seek(t); void stage.offsetWidth; };
window.__celRenderAt(0);
