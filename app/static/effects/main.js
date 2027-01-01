// Starts each visual effect on the pages that have a place for it.
// The site works without any of this: scripts only add decoration.
import { curlNoise } from "./curl.js";
import { asciiLoader } from "./loader.js";
import { rollingNumbers } from "./numbers.js";
import { sky } from "./sky.js";
import { textures } from "./texture.js";

for (const start of [sky, curlNoise, textures, asciiLoader, rollingNumbers]) {
  try {
    start();
  } catch (error) {
    console.warn(`Effect "${start.name}" is off:`, error); // one failing effect does not stop the others
  }
}
