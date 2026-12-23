// Run from the repository root: node --test Tests/website/mobile-navigation.test.cjs
const { test } = require("node:test");
const assert = require("node:assert/strict");
const { readFileSync } = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");

const html = readFileSync(path.join(__dirname, "../../website/index.html"), "utf8");

function setup() {
  let open = false;
  let focus;
  let expanded = "false";

  function eventTarget() {
    const listeners = new Map();
    return {
      addEventListener(name, handler) { listeners.set(name, handler); },
      emit(name, event = {}) { listeners.get(name)?.(event); }
    };
  }

  const nav = {
    ...eventTarget(),
    classList: {
      contains: () => open,
      toggle: (_, next = !open) => (open = next)
    }
  };
  const burger = {
    ...eventTarget(),
    setAttribute(name, value) {
      assert.equal(name, "aria-expanded");
      expanded = value;
    },
    focus() { focus = "burger"; }
  };
  const menu = { querySelector: () => ({ focus() { focus = "link"; } }) };
  const mobile = { ...eventTarget(), matches: true };
  const elements = { "#nav": nav, "#burger": burger, "#primary-menu": menu };
  const script = html.split("// Mobile nav + footer accordion")[1].split("// Scroll reveal")[0];
  vm.runInNewContext(script, {
    $: selector => elements[selector],
    matchMedia: query => {
      assert.equal(query, "(max-width: 960px)");
      return mobile;
    },
    document: { querySelectorAll: () => [] }
  });

  return { nav, burger, mobile, state: () => ({ open, expanded, focus }) };
}

test("menu button declares the controlled element and initial collapsed state", () => {
  assert.match(html, /<ul class="menu" id="primary-menu">/);
  const button = html.match(/<button[^>]*id="burger"[^>]*>/)[0];
  assert.match(button, /aria-controls="primary-menu"/);
  assert.match(button, /aria-expanded="false"/);
});

test("opening moves focus into the menu and toggling synchronizes aria-expanded", () => {
  const { burger, state } = setup();
  burger.emit("click");
  assert.deepEqual(state(), { open: true, expanded: "true", focus: "link" });
  burger.emit("click");
  assert.deepEqual(state(), { open: false, expanded: "false", focus: "burger" });
});

test("Escape closes an open mobile menu and restores toggle focus", () => {
  const { burger, nav, state } = setup();
  burger.emit("click");
  let prevented = false;
  nav.emit("keydown", { key: "Escape", preventDefault() { prevented = true; } });
  assert.equal(prevented, true);
  assert.deepEqual(state(), { open: false, expanded: "false", focus: "burger" });
});

test("other keys and Escape on a closed menu are left alone", () => {
  const { burger, nav, state } = setup();
  const preventDefault = () => assert.fail("Unexpected preventDefault");
  nav.emit("keydown", { key: "Escape", preventDefault });
  burger.emit("click");
  nav.emit("keydown", { key: "Tab", preventDefault });
  assert.equal(state().open, true);
});

test("crossing the desktop breakpoint clears mobile state without reopening on return", () => {
  const { burger, mobile, state } = setup();
  burger.emit("click");
  mobile.matches = false;
  mobile.emit("change");
  assert.equal(state().open, false);
  assert.equal(state().expanded, "false");
  mobile.matches = true;
  mobile.emit("change");
  assert.equal(state().open, false);
});

test("Escape on desktop is not intercepted", () => {
  const { nav, mobile } = setup();
  mobile.matches = false;
  nav.emit("keydown", { key: "Escape", preventDefault() { assert.fail("Desktop Escape intercepted"); } });
});
