// Shared by the canvas effects: sizing, the frame loop, and WebGL set-up.
const dark = matchMedia("(prefers-color-scheme: dark)");
export const calm = matchMedia("(prefers-reduced-motion: reduce)");
export const isDark = () => dark.matches;

// Calls draw(seconds, secondsSinceLastFrame) while the canvas is on screen.
// With reduced motion, or animate: false, it draws one still picture instead,
// and again only when the size or the colour scheme changes.
export function stage(canvas, draw, { density = Math.min(devicePixelRatio, 2), animate = true } = {}) {
  let frame = 0, last = 0, time = 0, visible = false;
  const moving = () => animate && !calm.matches;

  function tick(now) {
    const step = Math.min((now - last) / 1000, 0.05); // no jump after a pause
    last = now;
    time += step;
    draw(time, step);
    frame = requestAnimationFrame(tick);
  }
  function refresh() {
    cancelAnimationFrame(frame);
    if (!visible || !canvas.width || !canvas.height) return;
    if (moving()) {
      last = performance.now();
      frame = requestAnimationFrame(tick);
    } else {
      draw(time, 0);
    }
  }
  new ResizeObserver(() => {
    canvas.width = Math.round(canvas.clientWidth * density);
    canvas.height = Math.round(canvas.clientHeight * density);
    refresh();
  }).observe(canvas);
  new IntersectionObserver(([entry]) => {
    visible = entry.isIntersecting;
    refresh();
  }).observe(canvas);
  dark.addEventListener("change", refresh);
  calm.addEventListener("change", refresh);
}

// Compiles a fragment shader that fills the canvas. Returns null without WebGL.
export function shader(canvas, source) {
  const gl = canvas.getContext("webgl", { premultipliedAlpha: true, antialias: false, powerPreference: "low-power" });
  if (!gl) return null;
  const program = gl.createProgram();
  const parts = [
    [gl.VERTEX_SHADER, "attribute vec2 p; void main() { gl_Position = vec4(p, 0., 1.); }"],
    [gl.FRAGMENT_SHADER, `precision highp float;\n${NOISE}\n${source}`],
  ];
  for (const [type, text] of parts) {
    const part = gl.createShader(type);
    gl.shaderSource(part, text);
    gl.compileShader(part);
    gl.attachShader(program, part);
  }
  gl.linkProgram(program);
  if (!gl.getProgramParameter(program, gl.LINK_STATUS)) {
    const logs = gl.getAttachedShaders(program).map((part) => gl.getShaderInfoLog(part));
    throw new Error([gl.getProgramInfoLog(program), ...logs].join("\n"));
  }
  gl.useProgram(program);
  gl.bindBuffer(gl.ARRAY_BUFFER, gl.createBuffer());
  gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([-1, -1, 3, -1, -1, 3]), gl.STATIC_DRAW); // one big triangle
  gl.enableVertexAttribArray(0);
  gl.bindAttribLocation(program, 0, "p");
  gl.vertexAttribPointer(gl.getAttribLocation(program, "p"), 2, gl.FLOAT, false, 0, 0);

  const places = {};
  return {
    set(name, ...values) {
      places[name] ??= gl.getUniformLocation(program, name);
      gl[`uniform${values.length}f`](places[name], ...values);
    },
    setAll(name, vec4s) {
      gl.uniform4fv(gl.getUniformLocation(program, name), vec4s);
    },
    draw() {
      gl.viewport(0, 0, canvas.width, canvas.height);
      gl.drawArrays(gl.TRIANGLES, 0, 3);
    },
  };
}

const NOISE = `
float hash(vec2 p) {
  p = fract(p * vec2(123.34, 456.21));
  p += dot(p, p + 45.32);
  return fract(p.x * p.y);
}
float noise(vec2 p) {
  vec2 i = floor(p), f = fract(p);
  f = f * f * (3. - 2. * f);
  return mix(mix(hash(i), hash(i + vec2(1, 0)), f.x),
             mix(hash(i + vec2(0, 1)), hash(i + vec2(1, 1)), f.x), f.y);
}
float fbm(vec2 p) {  // several sizes of noise added together
  float sum = 0., size = .5;
  for (int i = 0; i < 4; i++) {
    sum += size * noise(p);
    p = mat2(1.6, 1.2, -1.2, 1.6) * p;
    size *= .5;
  }
  return sum;
}`;
