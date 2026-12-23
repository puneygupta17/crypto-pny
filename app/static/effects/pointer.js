// Effects that follow the mouse. They need a real pointer, so touch screens skip them.
import { calm } from "./stage.js";

const finePointer = matchMedia("(hover: hover) and (pointer: fine)").matches;

// Main buttons lean towards the pointer when it comes close.
export function magneticButtons() {
  if (!finePointer) return;
  const REACH = 45, PULL = 0.22, MOST = 6; // pixels, share of the distance, pixels
  const limit = (value) => Math.max(-MOST, Math.min(MOST, value));
  const buttons = [...document.querySelectorAll("button:not(.quiet), .button")].map((element) => ({ element, x: 0, y: 0 }));

  function pull(button, x, y) {
    if (button.x === x && button.y === y) return;
    Object.assign(button, { x, y });
    button.element.style.translate = `${x}px ${y}px`;
  }
  document.addEventListener("pointermove", ({ clientX, clientY }) => {
    for (const button of buttons) {
      const box = button.element.getBoundingClientRect();
      const dx = clientX - (box.left + box.width / 2), dy = clientY - (box.top + box.height / 2);
      const close = Math.abs(dx) < box.width / 2 + REACH && Math.abs(dy) < box.height / 2 + REACH;
      if (close && !calm.matches) pull(button, limit(dx * PULL), limit(dy * PULL));
      else pull(button, 0, 0);
    }
  }, { passive: true });
  document.documentElement.addEventListener("pointerleave", () => buttons.forEach((button) => pull(button, 0, 0)));
}

// A soft light inside cards. The CSS draws it; this only says where the pointer is.
export function spotlight() {
  if (!finePointer) return;
  document.addEventListener("pointermove", (event) => {
    const card = event.target.closest?.(".box, .bars, .stack");
    if (!card) return;
    const box = card.getBoundingClientRect();
    card.style.setProperty("--spot-x", `${event.clientX - box.left}px`);
    card.style.setProperty("--spot-y", `${event.clientY - box.top}px`);
  }, { passive: true });
}

// Each letter sits at its own depth, so letters shift by different amounts.
export function letterParallax() {
  const heading = document.querySelector("[data-parallax]");
  if (!heading) return;
  const text = heading.textContent.trim();
  const visual = document.createElement("span");
  visual.ariaHidden = "true"; // screen readers get the whole sentence from aria-label
  text.split(/\s+/).forEach((word, w) => {
    if (w) visual.append(" ");
    const group = document.createElement("span");
    group.className = "word"; // keeps a word on one line
    [...word].forEach((letter, i) => {
      const span = document.createElement("span");
      span.textContent = letter;
      span.style.setProperty("--depth", (0.35 + ((w * 5 + i * 7) % 11) / 11).toFixed(2));
      group.append(span);
    });
    visual.append(group);
  });
  heading.setAttribute("aria-label", text);
  heading.replaceChildren(visual);

  const move = (name, value) => heading.style.setProperty(name, calm.matches ? 0 : value.toFixed(3));
  addEventListener("scroll", () => move("--scrolled", Math.min(1, scrollY / 500)), { passive: true });
  if (!finePointer) return;
  addEventListener("pointermove", (event) => {
    move("--lean-x", (event.clientX / innerWidth) * 2 - 1);
    move("--lean-y", (event.clientY / innerHeight) * 2 - 1);
  }, { passive: true });
}
