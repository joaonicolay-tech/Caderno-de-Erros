const { test } = require("node:test");
const assert = require("node:assert/strict");
const { readFileSync } = require("node:fs");
const { join } = require("node:path");
const vm = require("node:vm");

const source = readFileSync(join(__dirname, "../src/static/js/performance-charts.js"), "utf8");
const names = ["disciplinas", "assuntos", "categorias", "respostas"];

function page({ saved = null, explicit = false, failStorage = false, initial = names[0] } = {}) {
  const panels = names.map((name) => ({ dataset: { performancePanel: name }, hidden: name !== initial }));
  const select = {
    value: initial,
    get selectedOptions() { return [{ textContent: this.value }]; },
    addEventListener(name, callback) { this[name] = callback; },
  };
  const submit = { hidden: false };
  const form = {
    querySelector: (selector) => selector === "select" ? select : submit,
    addEventListener() {},
  };
  const status = { textContent: "" };
  const analysis = {
    querySelector: (selector) => selector === ".chart-selector" ? form : status,
    querySelectorAll: () => panels,
    hasAttribute: () => explicit,
  };
  const localStorage = {
    getItem(key) {
      assert.equal(key, "cei.performance-chart");
      if (failStorage) throw new Error("blocked");
      return saved;
    },
    setItem(key, value) {
      assert.equal(key, "cei.performance-chart");
      if (failStorage) throw new Error("blocked");
      saved = value;
    },
  };
  vm.runInNewContext(source, { document: { querySelector: () => analysis }, localStorage });
  return {
    select, submit, status,
    shown: () => panels.filter((panel) => !panel.hidden).map((panel) => panel.dataset.performancePanel),
    saved: () => saved,
  };
}

test("switches across all four views and retains only the selected group in view", () => {
  const app = page();
  assert.equal(app.submit.hidden, true);
  for (const name of names) {
    app.select.value = name;
    app.select.change();
    assert.deepEqual(app.shown(), [name]);
    assert.equal(app.saved(), name);
    assert.match(app.status.textContent, new RegExp(name));
  }
});

test("restores an allowed choice and respects an explicitly opened chart", () => {
  assert.deepEqual(page({ saved: "respostas" }).shown(), ["respostas"]);
  assert.deepEqual(page({ saved: "unexpected" }).shown(), ["disciplinas"]);
  assert.deepEqual(page({ saved: "respostas", explicit: true, initial: "assuntos" }).shown(), ["assuntos"]);
});

test("switches charts when browser storage is unavailable", () => {
  const app = page({ failStorage: true });
  assert.deepEqual(app.shown(), ["disciplinas"]);
  app.select.value = "categorias";
  app.select.change();
  assert.deepEqual(app.shown(), ["categorias"]);
});
