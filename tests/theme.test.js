/* Run with node --test tests/theme.test.js; no package dependencies. */
const { test } = require("node:test");
const assert = require("node:assert/strict");
const { readFileSync } = require("node:fs");
const { join } = require("node:path");
const vm = require("node:vm");
const source = readFileSync(join(__dirname, "../src/static/js/theme.js"), "utf8");

function open(storage, { blockedRead = false, blockedWrite = false, ready = "loading" } = {}) {
  const root = { dataset: {} };
  const label = { textContent: "" };
  const status = { textContent: "" };
  const handlers = {};
  const button = {
    hidden: true, attrs: {},
    querySelector: () => label,
    setAttribute: (key, value) => button.attrs[key] = value,
    addEventListener: (type, handler) => handlers[type] = handler,
  };
  let loaded;
  const document = {
    documentElement: root, readyState: ready,
    getElementById: id => id === "theme-toggle" ? button : status,
    addEventListener: (name, handler) => { assert.equal(name, "DOMContentLoaded"); loaded = handler; },
  };
  const window = {
    matchMedia: () => { throw new Error("OS theme must not be consulted"); },
    localStorage: {
      getItem: key => { if (blockedRead) throw new Error("denied"); return storage[key] ?? null; },
      setItem: (key, value) => { if (blockedWrite) throw new Error("denied"); storage[key] = value; },
    },
  };
  vm.runInNewContext(source, { document, window });
  const earlyTheme = root.dataset.theme;
  if (loaded) loaded();
  return { root, button, label, status, earlyTheme, click: () => handlers.click() };
}

test("first access is dark before DOM ready and never consults OS appearance", () => {
  const page = open({});
  assert.equal(page.earlyTheme, "dark");
  assert.equal(page.button.hidden, false);
  assert.equal(page.button.attrs["aria-label"], "Ativar tema claro");
});

test("toggle persists light, restores on reopening, then persists dark", () => {
  const storage = {};
  const page = open(storage);
  page.click();
  assert.equal(page.root.dataset.theme, "light");
  assert.equal(storage["cei.theme"], "light");
  assert.equal(page.label.textContent, "Ativar tema escuro");
  assert.equal(page.button.attrs["aria-label"], page.label.textContent);
  assert.equal(page.status.textContent, "Tema claro ativado.");
  const reopened = open(storage, { ready: "complete" });
  assert.equal(reopened.earlyTheme, "light");
  reopened.click();
  assert.equal(storage["cei.theme"], "dark");
  assert.equal(open(storage).earlyTheme, "dark");
});

test("invalid stored values fall back to dark without changing unrelated storage", () => {
  for (const invalid of ["system", "LIGHT", "<script>", "", "null"]) {
    const storage = { "cei.theme": invalid, unrelated: "preserved" };
    const page = open(storage);
    assert.equal(page.earlyTheme, "dark");
    page.click();
    assert.equal(storage.unrelated, "preserved");
    assert.equal(storage["cei.theme"], "light");
  }
});

test("denied storage keeps local toggle usable and reports failure to save", () => {
  const page = open({}, { blockedRead: true, blockedWrite: true });
  assert.equal(page.earlyTheme, "dark");
  page.click();
  assert.equal(page.root.dataset.theme, "light");
  assert.match(page.status.textContent, /não pôde ser salva/);
  page.click();
  assert.equal(page.root.dataset.theme, "dark");
});
