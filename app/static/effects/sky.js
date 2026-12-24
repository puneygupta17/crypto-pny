// Dashboard background: domain warping (the mist) and god rays (the light).
import { shader, stage } from "./stage.js";

const SOURCE = `
uniform vec2 size;
uniform float time, dark, lean;

void main() {
  vec2 uv = gl_FragCoord.xy / size;
  vec2 p = vec2((uv.x - .5) * size.x / size.y, uv.y);

  // Domain warping: noise decides where the next noise is read, twice.
  vec2 at = p * 1.7;
  vec2 q = vec2(fbm(at + time * .02), fbm(at + vec2(5.2, 1.3)));
  vec2 r = vec2(fbm(at + 3. * q + vec2(1.7, 9.2) + time * .035), fbm(at + 3. * q + vec2(8.3, 2.8)));
  float mist = smoothstep(.25, .8, fbm(at + 3. * r));

  // God rays: walk from this pixel to the light and count the gaps in the clouds.
  vec2 light = vec2(lean * .25, 1.18);
  vec2 stride = (light - p) / 18.;
  vec2 walk = p + stride * hash(gl_FragCoord.xy);  // a random start hides the steps
  float open = 0., weight = 1., total = 0.;
  for (int i = 0; i < 18; i++) {
    vec2 from = walk - light;
    float angle = atan(from.x, -from.y);
    float cloud = noise(vec2(angle * 9. + time * .05, length(from) * .7 - time * .04));
    open += weight * smoothstep(.42, .7, cloud);
    total += weight;
    weight *= .95;
    walk += stride;
  }
  float rays = open / total * smoothstep(1.5, .1, distance(p, light));

  vec3 deep = mix(vec3(.45, .66, .98), vec3(.05, .20, .52), dark);
  vec3 cool = mix(vec3(.55, .86, .98), vec3(.08, .42, .62), dark);
  vec3 beam = mix(vec3(1.), vec3(.55, .80, 1.), dark);
  vec3 color = mix(deep, cool, clamp(length(q) * mist, 0., 1.));
  float alpha = mist * mix(.42, .50, dark);
  color = mix(color, beam, rays * mix(.9, .55, dark));
  alpha = clamp(alpha + rays * mix(.30, .42, dark), 0., .8);
  alpha *= smoothstep(0., .55, uv.y);
  gl_FragColor = vec4(color * alpha, alpha);
}`;

export function sky() {
  const canvas = document.querySelector("[data-sky]");
  const paint = canvas && shader(canvas, SOURCE);
  if (!paint) return;
  let target = 0, lean = 0;
  addEventListener("pointermove", (event) => { target = (event.clientX / innerWidth) * 2 - 1; }, { passive: true });

  // Mist has no fine detail, so a low resolution looks the same and costs far less.
  stage(canvas, (time, step) => {
    lean += (target - lean) * Math.min(1, step * 2);
    paint.set("size", canvas.width, canvas.height);
    paint.set("time", time + 20);
    paint.set("dark", 1); // the panel is navy in both colour schemes
    paint.set("lean", lean);
    paint.draw();
  }, { density: 0.5 });
}
