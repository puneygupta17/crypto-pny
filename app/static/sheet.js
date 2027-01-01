// On small screens the filters open as a sheet from the bottom edge.
// Without this file they stay on the page, above the results.
const sheet = document.querySelector(".sheet");
const opener = document.querySelector(".find-row [popovertarget]");
const head = sheet.querySelector(".sheet-head");
const small = matchMedia("(max-width: 52rem)");

function arrange() {
  sheet.popover = small.matches ? "auto" : null; // "auto": Esc or a tap outside closes it
  opener.hidden = !small.matches;
}
if ("popover" in HTMLElement.prototype) {
  small.addEventListener("change", arrange);
  arrange();
}

// Drag the top of the sheet: down closes it, up stretches less and less, like a rubber band.
const STRETCH = 60; // pixels it can never pass
let start = null, moved = 0;

head.addEventListener("pointerdown", (event) => {
  if (!sheet.popover || event.target.closest("button")) return;
  start = event.clientY;
  moved = 0;
  head.setPointerCapture(event.pointerId);
  sheet.classList.add("dragging");
});
head.addEventListener("pointermove", (event) => {
  if (start === null) return;
  moved = event.clientY - start;
  const shown = moved > 0 ? moved : (STRETCH * moved) / (STRETCH - moved);
  sheet.style.translate = `0 ${shown}px`;
});
function release(event) {
  if (start === null) return;
  start = null;
  sheet.classList.remove("dragging");
  sheet.style.translate = ""; // the stylesheet moves it back, or away
  if (event.type === "pointerup" && moved > sheet.offsetHeight / 4) sheet.hidePopover();
}
head.addEventListener("pointerup", release);
head.addEventListener("pointercancel", release);
