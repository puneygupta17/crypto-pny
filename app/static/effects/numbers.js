// Rolls the dashboard figures from the values you saw last time to the new ones.
// A figure that has not changed stays still, so movement always means news.
import { calm } from "./stage.js";

export function rollingNumbers() {
  for (const figure of document.querySelectorAll("[data-roll]")) {
    const text = figure.textContent, key = `figure:${figure.dataset.roll}`;
    let before = "";
    try {
      before = localStorage.getItem(key) ?? "";
      localStorage.setItem(key, text);
    } catch { /* storage is blocked: roll from zero */ }
    if (before === text || calm.matches) continue;

    const old = before.replace(/\D/g, ""), length = text.replace(/\D/g, "").length;
    let place = 0;
    const moves = [];
    figure.replaceChildren(...[...text].map((character) => {
      if (!/\d/.test(character)) return character;
      const digit = document.createElement("span");
      digit.className = "digit";
      digit.textContent = character;
      // Line the two numbers up from the right: units with units, tens with tens.
      moves.push([digit, Number(old[old.length - length + place++] ?? 0), Number(character)]);
      return digit;
    }));
    const rolls = moves.map(([digit, from, to], i) => digit.animate(
      [{ transform: `translateY(${-10 * from}%)` }, { transform: `translateY(${-10 * to}%)` }],
      { pseudoElement: "::before", duration: 600 + 60 * i, easing: "cubic-bezier(.2, .8, .2, 1)", fill: "both" },
    ).finished);
    Promise.allSettled(rolls).then(() => { figure.textContent = text; });
  }
}
