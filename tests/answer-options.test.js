const { test } = require("node:test");
const assert = require("node:assert/strict");
const { readFileSync } = require("node:fs");
const { join } = require("node:path");
const vm = require("node:vm");

const source = readFileSync(join(__dirname, "../src/static/js/answer-options.js"), "utf8");

function answerForm() {
  const options = Array.from({ length: 2 }, () => {
    const classes = new Set();
    const row = {
      classList: {
        add: (name) => classes.add(name),
        toggle: (name, enabled) => enabled ? classes.add(name) : classes.delete(name),
      },
      append(button) { this.button = button; },
    };
    const radio = { closest: () => ({ parentElement: row }), checked: false, disabled: false };
    return { radio, row, classes };
  });
  const evaluate = { disabled: false };
  return {
    options,
    evaluate,
    querySelectorAll: () => options.map(({ radio }) => radio),
    querySelector: () => evaluate,
  };
}

function documentFor(forms) {
  return {
    documentElement: { dataset: { theme: "dark" } },
    querySelectorAll: () => forms,
    createElement(tag) {
      assert.equal(tag, "button");
      return {
        setAttribute(name, value) { this[name] = value; },
        addEventListener(name, callback) {
          assert.equal(name, "click");
          this.click = callback;
        },
      };
    },
  };
}

test("eliminating a checked alternative clears and disables it; restoring leaves it unselected", () => {
  const form = answerForm();
  vm.runInNewContext(source, { document: documentFor([form]) });
  const { row, radio, classes } = form.options[0];
  radio.checked = true;
  assert.equal(row.button.type, "button");
  assert.equal(row.button["aria-label"], "Eliminar alternativa 1");

  row.button.click();
  assert.equal(radio.checked, false);
  assert.equal(radio.disabled, true);
  assert.equal(classes.has("is-eliminated"), true);
  assert.equal(row.button["aria-label"], "Restaurar alternativa 1");
  assert.equal(form.evaluate.disabled, false);

  row.button.click();
  assert.equal(radio.disabled, false);
  assert.equal(radio.checked, false);
  assert.equal(classes.has("is-eliminated"), false);
});

test("elimination is local to each form and survives changing the document theme", () => {
  const first = answerForm();
  const second = answerForm();
  const document = documentFor([first, second]);
  vm.runInNewContext(source, { document });

  first.options[0].row.button.click();
  document.documentElement.dataset.theme = "light";
  assert.equal(first.options[0].radio.disabled, true);
  assert.equal(second.options[0].radio.disabled, false);

  first.options[1].row.button.click();
  assert.equal(first.evaluate.disabled, true);
  assert.equal(second.evaluate.disabled, false);
  first.options[0].row.button.click();
  assert.equal(first.evaluate.disabled, false);
});
