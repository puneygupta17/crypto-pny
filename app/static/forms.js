// Help with typing and finding addresses. Every page works without this file.
// The server does the real checks; these hints only arrive sooner.

const ADDRESS = /^0x[0-9a-f]{40}$/i;
const RECENT = "recentlyViewed";
const MOST_RECENT = 5;

// Storage can be blocked or hold something unexpected: then there is no memory.
function remembered(key) {
  try { return JSON.parse(localStorage.getItem(key)); } catch { return null; }
}
function remember(key, value) {
  try { localStorage.setItem(key, JSON.stringify(value)); } catch { /* not kept */ }
}

const short = (address) => `${address.slice(0, 8)}…${address.slice(-6)}`;
const recent = () => {
  const list = remembered(RECENT);
  return Array.isArray(list) ? list.filter((a) => typeof a === "string" && ADDRESS.test(a)) : [];
};

function say(hint, message, bad = false) {
  hint.textContent = message;
  hint.classList.toggle("bad", bad);
}

// The same forgiving rules as tidy_address in domain/address.py.
function tidy(text) {
  const clean = text.trim().replace(/^["'`<>()[\]{}.,;:]+|["'`<>()[\]{}.,;:]+$/g, "").trim();
  if (/^[0-9a-f]{40}$/i.test(clean)) return `0x${clean}`;
  const found = new Set([...clean.matchAll(/0x([0-9a-f]{40})(?![0-9a-f])/gi)].map((m) => m[1]));
  return found.size === 1 ? `0x${[...found][0]}` : clean;
}

// Inline validation and autocomplete on the search box.
const box = document.querySelector("#address");
if (box) {
  const hint = document.querySelector("#address-hint");
  const options = document.querySelector("#suggestions");
  let timer;

  const check = (finished) => {
    const text = tidy(box.value);
    if (!text) say(hint, "");
    else if (ADDRESS.test(text)) say(hint, "Complete address. The checksum is checked when you look it up.");
    else if (!finished) say(hint, "");
    else if (/^0x[0-9a-f]*$/i.test(text)) say(hint, `An address has 40 characters after 0x. This has ${text.length - 2}.`, true);
    else say(hint, "This is not an Ethereum address: it starts with 0x and uses only 0-9 and a-f.", true);
  };

  box.addEventListener("input", () => {
    check(false);
    clearTimeout(timer);
    timer = setTimeout(async () => {
      const typed = box.value.trim();
      let found = [];
      if (/^0x[0-9a-f]{2,39}$/i.test(typed)) {
        try {
          const reply = await fetch(`/suggest?q=${encodeURIComponent(typed)}`);
          if (reply.ok) found = await reply.json();
        } catch { /* no suggestions */ }
      }
      if (typed !== box.value.trim()) return; // an older answer
      options.replaceChildren(...found.map((address) => new Option(address, address)));
    }, 200);
  });
  box.addEventListener("blur", () => check(true));
}

// Live preview of what will be saved on the Add page.
const many = document.querySelector("#addresses");
if (many) {
  const hint = document.querySelector("#addresses-hint");
  const preview = () => {
    const entries = many.value.replaceAll(",", " ").split(/\s+/).filter(Boolean);
    const bad = entries.filter((entry) => !ADDRESS.test(entry));
    const good = new Set(entries.filter((entry) => ADDRESS.test(entry)).map((entry) => entry.toLowerCase()));
    if (!entries.length) return say(hint, "");
    const problem = bad.length ? ` ${bad.length} not an address, first: ${bad[0].slice(0, 50)}` : "";
    say(hint, `${good.size} to save.${problem}`, bad.length > 0);
  };
  many.addEventListener("input", preview);
  preview();

  // Smart default: your last confidence. Category stays blank so it is always chosen on purpose.
  const confidence = document.querySelector("#confidence");
  const last = remembered("confidence");
  if (!many.value && [...confidence.options].some((o) => o.value === last)) confidence.value = last;
  confidence.addEventListener("change", () => remember("confidence", confidence.value));
}

// Recently viewed, kept only in this browser.
const viewed = document.querySelector("[data-viewed]")?.dataset.viewed;
if (viewed) remember(RECENT, [viewed, ...recent().filter((a) => a !== viewed)].slice(0, MOST_RECENT));

const panel = document.querySelector("[data-recent]");
const others = recent().filter((a) => a !== viewed);
if (panel && others.length) {
  panel.querySelector("ul").append(...others.map((address) => {
    const link = document.createElement("a");
    link.href = `/lookup?address=${address}`;
    link.title = address;
    link.textContent = short(address);
    const item = document.createElement("li");
    item.append(link);
    return item;
  }));
  panel.querySelector("button").addEventListener("click", () => {
    remember(RECENT, []);
    panel.hidden = true;
  });
  panel.hidden = false;
}

// Copy button in the action bar.
const copy = document.querySelector("[data-copy]");
if (copy && navigator.clipboard) {
  let reset;
  copy.hidden = false;
  copy.addEventListener("click", async () => {
    const label = copy.querySelector("[aria-live]");
    clearTimeout(reset);
    try {
      await navigator.clipboard.writeText(copy.dataset.copy);
      label.textContent = "Copied";
      copy.classList.add("done");
    } catch {
      label.textContent = "Copy failed";
    }
    reset = setTimeout(() => {
      label.textContent = "Copy address";
      copy.classList.remove("done");
    }, 2000);
  });
}
