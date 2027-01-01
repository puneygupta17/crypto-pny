// Dashboard background: mist made by domain warping.
import { shader, stage } from "./stage.js";

const SOURCE = `
uniform vec2 size;
uniform float time, dark;

void main() {
  vec2 uv = gl_FragCoord.xy / size;
  vec2 p = vec2((uv.x - .5) * size.x / size.y, uv.y);

  // Domain warping: noise decides where the next noise is read, twice.
  vec2 at = p * 1.7;
  vec2 q = vec2(fbm(at + time * .02), fbm(at + vec2(5.2, 1.3)));
  vec2 r = vec2(fbm(at + 3. * q + vec2(1.7, 9.2) + time * .035), fbm(at + 3. * q + vec2(8.3, 2.8)));
  float mist = smoothstep(.25, .8, fbm(at + 3. * r));

  vec3 deep = mix(vec3(.45, .66, .98), vec3(.05, .20, .52), dark);
  vec3 cool = mix(vec3(.55, .86, .98), vec3(.08, .42, .62), dark);
  vec3 color = mix(deep, cool, clamp(length(q) * mist, 0., 1.));
  float alpha = mist * mix(.42, .50, dark);
  alpha *= smoothstep(0., .55, uv.y);
  gl_FragColor = vec4(color * alpha, alpha);
}`;

export function sky() {
  const canvas = document.querySelector("[data-sky]");
  const paint = canvas && shader(canvas, SOURCE);
  if (!paint) return;

  // Mist has no fine detail, so a low resolution looks the same and costs far less.
  stage(canvas, (time) => {
    paint.set("size", canvas.width, canvas.height);
    paint.set("time", time + 20);
    paint.set("dark", 1); // the panel is navy in both colour schemes
    paint.draw();
  }, { density: 0.5 });
}
