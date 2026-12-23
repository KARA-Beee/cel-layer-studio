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
fit(lead, [lead.textContent]);

function kinetic() {
  const split = splitText(hit, { chars: true, words: false, lines: false, accessible: false });
  split.resizeObserver.disconnect();
  const { chars } = split;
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
  const from = cue.from_text ?? cue.lead;
  const to = cue.to_text ?? cue.hit;
  fit(hit, [to, from]);
  const duration = Math.min(850, seconds * 500);
  const text = new TextMorph({ element: hit, duration, locale: "ja", respectReducedMotion: false });
  text.update(from);
  text.update(to);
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

fit(hit, [hit.textContent]);
const seek = { anime_kinetic: kinetic, rough_highlight: rough, torph_morph: morph }[cue.preset]();
window.__celRenderAt = t => { seek(t); };
window.__celRenderAt(0);
