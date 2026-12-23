// Curl noise: particles that swirl like smoke and flow around the search box.
import { calm, isDark, stage } from "./stage.js";

const TRAIL = 36;          // positions remembered per particle
const SAMPLE = 1 / 25;     // seconds between them, so every screen gets the same length
const SPEED = 5200;        // turns the slope of the field into pixels per second
const SIZE = 0.0042;       // smaller number, larger swirls
const FADE_STEPS = 5;

const table = Uint8Array.from({ length: 512 }, (_, i) => (Math.imul((i & 255) + 11, 2654435761) >>> 13) & 255);
const smooth = (t) => t * t * t * (t * (t * 6 - 15) + 10);
const mix = (a, b, t) => a + (b - a) * t;

function slope(hash, x, y, z) { // Perlin's 12 gradient directions
  const h = hash & 15, u = h < 8 ? x : y, v = h < 4 ? y : h === 12 || h === 14 ? x : z;
  return (h & 1 ? -u : u) + (h & 2 ? -v : v);
}

function perlin(x, y, z) {
  const X = Math.floor(x), Y = Math.floor(y), Z = Math.floor(z);
  x -= X; y -= Y; z -= Z;
  const u = smooth(x), v = smooth(y), w = smooth(z);
  const at = (i, j, k) =>
    slope(table[table[table[(X + i) & 255] + ((Y + j) & 255)] + ((Z + k) & 255)], x - i, y - j, z - k);
  const layer = (k) => mix(mix(at(0, 0, k), at(1, 0, k), u), mix(at(0, 1, k), at(1, 1, k), u), v);
  return mix(layer(0), layer(1), w);
}

export function curlNoise() {
  const canvas = document.querySelector("[data-curl]");
  if (!canvas) return;
  const pen = canvas.getContext("2d");
  const search = document.querySelector(".hero .search");
  let particles = [], width = 0, height = 0, wall = null;

  // How far a point is from the search box, from 0 (touching) to 1 (60px or more).
  function clearance(x, y) {
    const dx = Math.max(wall.left - x, 0, x - wall.right), dy = Math.max(wall.top - y, 0, y - wall.bottom);
    return smooth(Math.min(1, Math.hypot(dx, dy) / 60));
  }
  // The field is a height map. Moving along its contour lines, never up or down,
  // is what "curl" means: nothing bunches up or drains away. Flattening it at the
  // search box makes the contours, and so the particles, go around the box.
  const potential = (x, y, t) => perlin(x * SIZE, y * SIZE, t) * clearance(x, y);

  function place(p) {
    p.x = Math.random() * width;
    p.y = Math.random() * height;
    p.life = 2 + Math.random() * 6;
    p.trail = [];
    p.wait = 0;
  }
  function reset() {
    width = canvas.clientWidth;
    height = canvas.clientHeight;
    const box = search.getBoundingClientRect(), own = canvas.getBoundingClientRect();
    wall = { left: box.left - own.left, right: box.right - own.left, top: box.top - own.top, bottom: box.bottom - own.top };
    particles = Array.from({ length: Math.min(420, Math.round((width * height) / 2200)) }, () => ({}));
    particles.forEach(place);
  }
  function move(time, step) {
    const t = time * 0.06, e = 1;
    for (const p of particles) {
      const here = potential(p.x, p.y, t);
      const vx = (potential(p.x, p.y + e, t) - here) / e, vy = -(potential(p.x + e, p.y, t) - here) / e;
      p.wait -= step;
      if (p.wait <= 0) {
        p.wait += SAMPLE;
        p.trail.push(p.x, p.y);
        if (p.trail.length > TRAIL * 2) p.trail.splice(0, 2);
      }
      p.x += vx * SPEED * step;
      p.y += vy * SPEED * step;
      p.life -= step;
      if (p.life < 0 || p.x < -20 || p.y < -20 || p.x > width + 20 || p.y > height + 20) place(p);
    }
  }
  function paint() {
    const density = canvas.width / width;
    pen.setTransform(density, 0, 0, density, 0, 0);
    pen.clearRect(0, 0, width, height);
    pen.lineWidth = 1.1;
    pen.strokeStyle = isDark() ? "#7cc4ff" : "#0066cc";
    for (let part = 0; part < FADE_STEPS; part++) { // the tail is faint, the head is clear
      pen.globalAlpha = ((part + 1) / FADE_STEPS) * (isDark() ? 0.42 : 0.3);
      pen.beginPath();
      for (const { trail } of particles) {
        const points = trail.length / 2;
        const from = Math.floor((part * (points - 1)) / FADE_STEPS), to = Math.floor(((part + 1) * (points - 1)) / FADE_STEPS);
        if (to <= from) continue;
        pen.moveTo(trail[from * 2], trail[from * 2 + 1]);
        for (let i = from + 1; i <= to; i++) pen.lineTo(trail[i * 2], trail[i * 2 + 1]);
      }
      pen.stroke();
    }
  }

  stage(canvas, (time, step) => {
    if (width !== canvas.clientWidth || height !== canvas.clientHeight) reset();
    if (calm.matches) for (let i = 0; i < TRAIL; i++) move(i * SAMPLE, SAMPLE); // a still picture of the flow
    else move(time, step);
    paint();
  });
}
