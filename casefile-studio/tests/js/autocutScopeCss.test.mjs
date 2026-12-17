// v0.6.3 NyRA AutoCut's own CSS is used unchanged, scoped under .nyra-autocut so nothing leaks
// into Casefile (and Casefile's rules do not reach it: it lives in a shadow root as well).
import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { scopeCss, scopeSelector } from "../../web/src/autocut/scopeCss.mjs";

test("page-level selectors become the AutoCut root", () => {
  for (const s of [":root", "html", "body", "#root"]) assert.deepEqual(scopeSelector(s), [".nyra-autocut"]);
  assert.deepEqual(scopeSelector("*"), [".nyra-autocut", ".nyra-autocut *"]);
  assert.deepEqual(scopeSelector('html[data-theme="light"] .card'), ['.nyra-autocut[data-theme="light"] .card']);
  assert.deepEqual(scopeSelector("button:hover"), [".nyra-autocut button:hover"]);
});

test("rules, media queries and keyframes", () => {
  const out = scopeCss(
    "* { box-sizing: border-box } .a, .b > i { color: red }\n@media (max-width: 900px) { .c { height: 100vh } }\n@keyframes spin { from { opacity: 0 } to { opacity: 1 } }",
  );
  assert.match(out, /\.nyra-autocut \.a,\s*\.nyra-autocut \.b > i/);
  assert.match(out, /@media \(max-width: 900px\)\s*\{\s*\.nyra-autocut \.c/);
  assert.match(out, /calc\(100vh \/ var\(--nyra-zoom, ?1\)\)/);
  assert.match(out, /@keyframes spin \{\s*from/);
  assert.doesNotMatch(out, /\.nyra-autocut from|\.nyra-autocut to/);
});

test("every rule of the desktop app's CSS is scoped", () => {
  let total = 0;
  for (const file of ["index.css", "App.css"]) {
    const css = readFileSync(new URL(`../../autocut/src/${file}`, import.meta.url), "utf8");
    const out = scopeCss(css);
    const selectors = out
      .replace(/\/\*[\s\S]*?\*\//g, "")
      .replace(/@keyframes[^{]+\{(?:[^{}]*\{[^{}]*\})*[^{}]*\}/g, "")
      .match(/(^|[{}])\s*([^{}@]+)\{/g)
      .map((m) => m.replace(/^[{}]\s*/, "").replace(/\{$/, "").trim())
      .filter(Boolean);
    total += selectors.length;
    for (const list of selectors)
      for (const s of list.split(","))
        assert.ok(s.trim().startsWith(".nyra-autocut"), `${file}: ${s.trim()}`);
  }
  assert.ok(total > 100);
});
