// The servers of the last visit, kept in this browser. Only the fields listed
// here are read and stored; an address which carries a secret is left out.

import { byId } from "./dom.js";

const KEY = "git-mirror-servers";
const LONGEST = 500;

// What is stored under each name, the field it belongs to, and what it may hold.
const KINDS = {
  "source-provider": () => true,
  "destination-provider": () => true,
};
const ADDRESSES = {
  "source-url": isPlainAddress,
  "source-git-url": isPlainAddress,
  "destination-url": isPlainAddress,
  "destination-git-url": isPlainAddress,
};
const OWNERS = {
  owner: isOwner,
  "destination-owner": isOwner,
};
const FIELDS = { ...KINDS, ...ADDRESSES, ...OWNERS };

// Over HTTP even a user name alone can be a secret, so "@" is refused there;
// "ssh://git@host" is an ordinary address. A query can hold a secret as well.
function isPlainAddress(text) {
  let address;
  try {
    address = new URL(text);
  } catch {
    return false;
  }
  if (address.password || /[?#]/.test(text)) return false;
  if (address.protocol === "ssh:") return true;
  return /^https?:$/.test(address.protocol) && !text.includes("@");
}

function isOwner(text) {
  return /^[\w.~/-]+$/.test(text);
}

// The part of an object which may be kept: known fields with harmless text.
function safe(values) {
  const kept = {};
  for (const [name, allowed] of Object.entries(FIELDS)) {
    const value = values?.[name];
    if (typeof value === "string" && value && value.length <= LONGEST && allowed(value)) kept[name] = value;
  }
  return kept;
}

function load() {
  try {
    return safe(JSON.parse(localStorage.getItem(KEY)));
  } catch {
    return {};
  }
}

function save() {
  const values = {};
  for (const name of Object.keys(FIELDS)) values[name] = byId(name).value.trim();
  try {
    localStorage.setItem(KEY, JSON.stringify(safe(values)));
    byId("forget").disabled = false;
  } catch {
    // Without storage the fields last until the page is closed.
  }
}

function fill(values) {
  for (const role of ["source", "destination"]) {
    const kind = byId(`${role}-provider`);
    const offered = [...kind.options].some((option) => option.value === values[`${role}-provider`]);
    // The address of a kind which is no longer offered means nothing to another.
    if (!offered) continue;
    kind.value = values[`${role}-provider`];
    kind.dispatchEvent(new Event("change"));
    for (const part of ["url", "git-url"]) byId(`${role}-${part}`).value = values[`${role}-${part}`] || "";
  }
  for (const name of Object.keys(OWNERS)) byId(name).value = values[name] || "";
}

// Forgetting empties both forms, every field of them, and the owners.
function forget() {
  try {
    localStorage.removeItem(KEY);
  } catch {
    // Nothing was stored.
  }
  for (const input of document.querySelectorAll("fieldset[data-role] input")) input.value = "";
  for (const name of Object.keys(OWNERS)) byId(name).value = "";
  for (const name of Object.keys(KINDS)) {
    byId(name).selectedIndex = 0;
    byId(name).dispatchEvent(new Event("change"));
  }
  byId("forget").disabled = true;
}

function isAvailable() {
  try {
    localStorage.setItem(`${KEY}-test`, "1");
    localStorage.removeItem(`${KEY}-test`);
    return true;
  } catch {
    return false;
  }
}

// Fill in the servers of the last visit and keep the ones of this visit.
// Call it once the forms of both hosts are built.
export function rememberServers() {
  if (!isAvailable()) return;
  const values = load();
  fill(values);
  byId("remembered").hidden = false;
  byId("forget").disabled = Object.keys(values).length === 0;
  byId("forget").addEventListener("click", forget);
  document.addEventListener("change", (event) => {
    if (Object.hasOwn(FIELDS, event.target.id)) save();
  });
}
