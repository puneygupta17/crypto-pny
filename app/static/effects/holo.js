// Holographic foil on the dashboard tiles. One canvas behind all four, because
// browsers limit how many WebGL canvases a page can have.
import { isDark, shader, stage } from "./stage.js";

const MAX_TILES = 4;
const SOURCE = `
uniform vec2 size, pointer;
uniform float time, dark, density, near;
uniform vec4 tiles[${MAX_TILES}];  // centre x, centre y, half width, half height

float edge(vec2 p, vec4 tile, float radius) {  // distance to a rounded rectangle
  vec2 d = abs(p - tile.xy) - tile.zw + radius;
  return length(max(d, 0.)) + min(max(d.x, d.y), 0.) - radius;
}
void main() {
  vec2 p = vec2(gl_FragCoord.x, size.y - gl_FragCoord.y) / density;
  float d = 1e5;
  for (int i = 0; i < ${MAX_TILES}; i++) d = min(d, edge(p, tiles[i], 22.));
  float inside = smoothstep(.5, -.5, d);
  float rim = smoothstep(-2.2, -.8, d);
  float glow = near * smoothstep(230., 0., distance(p, pointer));

  // Foil splits light by angle, so the colour depends on place, tilt and grain.
  vec2 tilt = (pointer / size * density - .5) * near;
  float film = dot(p, vec2(.0042, .0065)) + fbm(p * .008) * .9 + tilt.x * .8 + tilt.y * .5 + time * .035;
  vec3 rainbow = .5 + .5 * cos(6.2832 * (film + vec3(0., .33, .67)));
  float grating = .5 + .5 * sin((p.x + p.y) * 1.6);
  float glint = step(.988, hash(floor(p / 1.5))) * glow;

  vec3 surface = mix(vec3(1.), vec3(.086, .086, .09), dark);
  vec3 foil = mix(mix(vec3(1.), rainbow, .55), rainbow * .62, dark);
  float amount = .05 + glow * (.34 + .12 * grating);
  amount = max(amount, rim * (.55 + .45 * glow));
  vec3 color = mix(surface, foil, amount) + glint * .35;
  gl_FragColor = vec4(min(color, 1.) * inside, inside);
}`;

export function holo() {
  const grid = document.querySelector(".tiles");
  if (!grid) return;
  const canvas = document.createElement("canvas");
  canvas.ariaHidden = "true";
  const paint = shader(canvas, SOURCE);
  if (!paint) return; // the tiles keep their plain background
  grid.append(canvas);
  grid.classList.add("holo");
  canvas.addEventListener("webglcontextlost", () => {
    grid.classList.remove("holo");
    canvas.remove();
  });

  const pointer = { x: 0, y: 0, near: 0, target: 0 };
  grid.addEventListener("pointermove", (event) => {
    const box = canvas.getBoundingClientRect();
    pointer.x = event.clientX - box.left;
    pointer.y = event.clientY - box.top;
    pointer.target = 1;
  }, { passive: true });
  grid.addEventListener("pointerleave", () => { pointer.target = 0; });

  stage(canvas, (time, step) => {
    pointer.near += (pointer.target - pointer.near) * Math.min(1, step * 7);
    const density = canvas.width / canvas.clientWidth;
    const rects = new Float32Array(MAX_TILES * 4);
    [...grid.querySelectorAll(".tile")].slice(0, MAX_TILES).forEach((tile, i) => {
      const half = [tile.offsetWidth / 2, tile.offsetHeight / 2];
      rects.set([tile.offsetLeft + half[0], tile.offsetTop + half[1], ...half], i * 4);
    });
    paint.setAll("tiles", rects);
    paint.set("size", canvas.width, canvas.height);
    paint.set("pointer", pointer.x, pointer.y);
    paint.set("near", pointer.near);
    paint.set("density", density);
    paint.set("time", time);
    paint.set("dark", isDark() ? 1 : 0);
    paint.draw();
  });
}
