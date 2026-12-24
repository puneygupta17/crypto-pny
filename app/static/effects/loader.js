// Shows a message while the server works on a slow form.
// It appears only on forms marked data-wait, and only if the wait is noticeable.
export function waitingMessage() {
  const forms = document.querySelectorAll("form[data-wait]");
  if (!forms.length) return;
  const add = (parent, tag) => parent.appendChild(document.createElement(tag));
  const dialog = add(document.body, "dialog");
  dialog.className = "loader";
  const message = add(dialog, "p");
  message.id = "loader-message";
  dialog.setAttribute("aria-labelledby", message.id);
  add(dialog, "progress").setAttribute("aria-labelledby", message.id);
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
      const seconds = Math.floor((performance.now() - began) / 1000);
      clock.textContent = `${seconds} s. The page changes when it finishes. Esc hides this; the work continues.`;
    };
    update();
    dialog.showModal();
    timer = setInterval(update, 1000);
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
