// How much space the chosen repositories need, compared with what is free.
// It informs and never blocks: the sizes are what the source reports.

import { byId, bytes, say } from "./dom.js";

let sizes = new Map(); // of the repositories which were listed, by "owner/name"
let storage = null;
let chosen = () => [];

const add = (numbers) => numbers.reduce((a, b) => a + b, 0);

// The bytes still to be downloaded: what a local copy holds is there already.
const missing = (path) => Math.max(0, sizes.get(path) - (storage?.copies[path] ?? 0));

function show() {
  const total = byId("space-total");
  const warning = byId("space-warning");
  const paths = [...new Set(chosen())];
  const known = paths.filter((path) => Number.isFinite(sizes.get(path)));
  const unknown = paths.length - known.length;
  say(total, "");
  say(warning, "");
  if (!sizes.size || !paths.length) return;
  const sum = add(known.map((path) => sizes.get(path)));
  const not = unknown ? `The size of ${unknown} ${unknown === 1 ? "repository" : "repositories"} is unknown` : "";
  say(total, known.length ? `Size at the source: ${bytes(sum)}.${not && ` ${not} and is not included.`}` : `${not}.`);
  if (!storage) return;
  const kept = byId("keep-copies").checked;
  const needs = known.map(missing);
  const need = kept ? add(needs) : Math.max(0, ...needs);
  if (need <= storage.free) return;
  say(
    warning,
    `The chosen repositories need about ${bytes(need)} more space${unknown ? ", without those of unknown size" : ""}, ` +
      `and ${bytes(storage.free)} is free. ` +
      (kept ? "Choose fewer, free some space, or do not keep the copies." : "The largest one will not fit: free some space or leave it out."),
    "error",
  );
}

// Remember the sizes of a list; one of another server or owner replaces it.
export function setSizes(owner, repositories) {
  sizes = new Map(repositories.map((item) => [`${owner}/${item.name}`, item.size]));
  show();
}

export function setStorage(answer) {
  storage = answer;
  show();
}

// "paths" returns the chosen repositories as "owner/name".
export function initSpace(paths) {
  chosen = paths;
  for (const id of ["names", "owner"]) byId(id).addEventListener("input", show);
  byId("keep-copies").addEventListener("change", show);
  // Another source has other repositories, even under the same names.
  document.querySelector('[data-role="source"]').addEventListener("input", () => setSizes("", []));
}
