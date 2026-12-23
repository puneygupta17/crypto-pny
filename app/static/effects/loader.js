// ASCII preloader: a spinning coin while the server works on a slow form.
// It appears only on forms marked data-wait, and only if the wait is noticeable.
import { calm } from "./stage.js";

const COLUMNS = 46, ROWS = 21, THICK = 0.13;
const SHADES = " .:-=+*#%@";
const EMBLEM = [ // the & from the logo
  ".###...",
  "#...#..",
  "#...#..",
  ".###...",
  "##..#.#",
  "#....#.",
  ".####.#",
];

function onEmblem(u, v) {
  const row = EMBLEM[Math.floor((v + 0.62) / 1.24 * EMBLEM.length)];
  return row?.[Math.floor((u + 0.55) / 1.1 * row.length)] === "#";
}

// For each character, find which part of the turning coin is behind it.
export function coin(angle) {
  const cos = Math.cos(angle), sin = Math.sin(angle), facing = Math.sign(cos) || 1;
  let picture = "";
  for (let row = 0; row < ROWS; row++) {
    const y = ((row + 0.5) / ROWS) * 2.1 - 1.05;
    for (let column = 0; column < COLUMNS; column++) {
      const x = (((column + 0.5) / COLUMNS) * 2 - 1) * 1.15;
      let light = 0;
      const u = (x - facing * THICK * sin) / cos, radius = Math.hypot(u, y);
      if (Math.abs(cos) > 0.03 && radius < 1) {
        const raised = radius > 0.86 || onEmblem(u * facing, y);
        light = (raised ? 0.95 : 0.28) * (0.45 + 0.55 * Math.abs(cos));
      } else if (Math.abs(y) < 1 && Math.abs(sin) > 0.03) {
        const side = -Math.sign(sin) * Math.sqrt(1 - y * y);
        if (Math.abs((x - side * cos) / sin) <= THICK) light = 0.35 + 0.35 * Math.abs(sin);
      }
      picture += SHADES[Math.round(light * (SHADES.length - 1))];
    }
    picture += "\n";
  }
  return picture;
}

export function asciiLoader() {
  const forms = document.querySelectorAll("form[data-wait]");
  if (!forms.length) return;
  const add = (parent, tag, text = "") => {
    const element = document.createElement(tag);
    element.textContent = text;
    parent.append(element);
    return element;
  };
  const dialog = add(document.body, "dialog");
  dialog.className = "loader";
  const art = add(dialog, "pre");
  art.ariaHidden = "true";
  const message = add(dialog, "p");
  message.id = "loader-message";
  dialog.setAttribute("aria-labelledby", message.id);
  const clock = add(dialog, "small");

  let delay = 0, timer = 0;
  function stop() {
    clearTimeout(delay);
    clearInterval(timer);
    if (dialog.open) dialog.close();
  }
  function show(text) {
    const began = performance.now();
    message.textContent = text;
    const update = () => {
      const seconds = (performance.now() - began) / 1000;
      art.textContent = coin(calm.matches ? 0.5 : seconds * 2.2 + 0.5);
      clock.textContent = `${Math.floor(seconds)} s. The page changes when it finishes. Esc hides this; the work continues.`;
    };
    update();
    dialog.showModal();
    timer = setInterval(update, 60);
  }
  dialog.addEventListener("close", () => clearInterval(timer));
  addEventListener("pagehide", stop); // so the Back button does not bring it back
  for (const form of forms) {
    form.addEventListener("submit", () => {
      stop();
      delay = setTimeout(show, 300, form.dataset.wait);
    });
  }
}
