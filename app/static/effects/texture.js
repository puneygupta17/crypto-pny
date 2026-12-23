// Canvas textures: banknote-style engraving drawn from a piece of text.
// The same address or source name always gives the same pattern.
import { stage } from "./stage.js";

function numbersFrom(text) { // FNV-1a hash, then the mulberry32 generator: 0 to 1, repeatable
  let state = 2166136261;
  for (const letter of text) state = Math.imul(state ^ letter.codePointAt(0), 16777619);
  return () => {
    state = (state + 0x6d2b79f5) | 0;
    let t = Math.imul(state ^ (state >>> 15), 1 | state);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

function engrave(canvas) {
  const next = numbersFrom(canvas.dataset.texture.toLowerCase());
  const pen = canvas.getContext("2d");
  const { width, height } = canvas, unit = height / 100;
  const waves = Array.from({ length: 3 }, () => ({
    turns: 1 + Math.floor(next() * 7), start: next() * 6.283, twist: (next() - 0.5) * 0.5, tall: 8 + next() * 17,
  }));
  pen.clearRect(0, 0, width, height);
  pen.strokeStyle = pen.fillStyle = getComputedStyle(canvas).color;

  pen.lineWidth = Math.max(0.7, unit * 0.7);
  pen.globalAlpha = 0.5;
  for (let line = 0; line < 30; line++) {
    pen.beginPath();
    for (let x = 0; x <= width; x += 3) {
      let y = 50 + (line - 14.5) * 1.5;
      for (const w of waves) y += w.tall * Math.sin((x / width) * w.turns * 6.283 + w.start + line * w.twist);
      pen.lineTo(x, y * unit);
    }
    pen.stroke();
  }
  pen.globalAlpha = 0.14; // paper grain
  for (let i = (width * height) / 90; i > 0; i--) pen.fillRect(next() * width, next() * height, 1.5, 1.5);
}

export function textures() {
  for (const canvas of document.querySelectorAll("[data-texture]")) {
    stage(canvas, () => engrave(canvas), { animate: false });
  }
}
