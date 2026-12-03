const { test } = require("node:test");
const assert = require("node:assert/strict");
const { readFileSync } = require("node:fs");
const { join } = require("node:path");
const vm = require("node:vm");
const source = readFileSync(join(__dirname, "../src/static/js/navigation.js"), "utf8");

function page(wide, focusInside = false) {
  let focused = false;
  let resize;
  const media = { matches: wide, addEventListener: (name, callback) => { assert.equal(name, "change"); resize = callback; } };
  const menu = { open: false, querySelector: () => ({ focus: () => focused = true }), contains: () => focusInside };
  const document = { documentElement: { dataset: {} }, activeElement: {}, getElementById: () => menu };
  const window = { matchMedia: query => { assert.equal(query, "(min-width: 64rem)"); return media; } };
  vm.runInNewContext(source, { document, window });
  return { menu, document, focused: () => focused, resize: value => { media.matches = value; resize(); } };
}
test("desktop sidebar opens; narrow menu starts closed", () => {
  assert.equal(page(true).menu.open, true);
  assert.equal(page(false).menu.open, false);
});
test("resize adapts menu and returns focus from a collapsing menu", () => {
  const current = page(true, true);
  current.resize(false);
  assert.equal(current.menu.open, false);
  assert.equal(current.focused(), true);
  current.resize(true);
  assert.equal(current.menu.open, true);
});
test("form focus outside the menu is preserved on resize", () => {
  const current = page(true, false);
  current.resize(false);
  assert.equal(current.focused(), false);
  current.menu.open = true; // Native details interaction remains independent.
  assert.equal(current.menu.open, true);
});
test("first access without workspace menu needs no media query", () => {
  vm.runInNewContext(source, { document: { getElementById: () => null } });
});
