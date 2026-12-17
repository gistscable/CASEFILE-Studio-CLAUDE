// v0.6.3 NyRA AutoCut's stylesheets, unchanged in the repository
// (autocut/src/App.css and index.css), scoped at build time under the
// AutoCut root class. Used by web/build.mjs; also run by the tests.
//
// * Page-level selectors (:root, html, body, #root) become the root itself.
// * html[data-theme="light"] X (the desktop light theme) becomes
//   .nyra-autocut[data-theme="light"] X.
// * Everything else gets the root class in front.
// * 100vh becomes 100vh divided by the interface zoom, because Electron's
//   zoom factor scales the window while CSS zoom on the root scales vh too.
//
// The scoped CSS is placed inside AutoCut's shadow root, so Casefile's
// styles cannot reach in and AutoCut's cannot reach out.

export const SCOPE = ".nyra-autocut";

const PAGE = new Set([":root", "html", "body", "#root"]);
const LIGHT = /^html\[data-theme=(["']?)(light|dark)\1\]\s*(.*)$/;

export const scopeSelector = (selector, scope = SCOPE) => {
  const s = selector.trim().replace(/\s+/g, " ");
  if (!s) return [];
  if (PAGE.has(s)) return [scope];
  const theme = s.match(LIGHT);
  if (theme) {
    const root = `${scope}[data-theme="${theme[2]}"]`;
    let rest = theme[3].trim();
    if (!rest || PAGE.has(rest)) return [root];
    rest = rest.replace(/^(body|#root)\s+/, "");
    return [`${root} ${rest}`];
  }
  if (s === "*") return [scope, `${scope} *`];
  const page = s.match(/^(html|body|#root)\s+(.+)$/);
  if (page) return [`${scope} ${page[2]}`];
  return [`${scope} ${s}`];
};

// Split a selector list on top-level commas (not inside :is(), [..] or "..").
export const splitSelectors = (list) => {
  const out = [];
  let depth = 0;
  let quote = "";
  let current = "";
  for (const ch of list) {
    if (quote) {
      if (ch === quote) quote = "";
    } else if (ch === '"' || ch === "'") quote = ch;
    else if (ch === "(" || ch === "[") depth += 1;
    else if (ch === ")" || ch === "]") depth -= 1;
    else if (ch === "," && depth === 0) {
      out.push(current);
      current = "";
      continue;
    }
    current += ch;
  }
  out.push(current);
  return out.map((s) => s.trim()).filter(Boolean);
};

const scaleViewport = (body) =>
  body.replace(/(^|[^\w.-])100vh\b/g, "$1calc(100vh / var(--nyra-zoom, 1))");

// Find the "}" that closes the block whose "{" is at `open`.
const closing = (css, open) => {
  let depth = 0;
  let quote = "";
  for (let i = open; i < css.length; i += 1) {
    const ch = css[i];
    if (quote) {
      if (ch === "\\") i += 1;
      else if (ch === quote) quote = "";
    } else if (ch === '"' || ch === "'") quote = ch;
    else if (ch === "/" && css[i + 1] === "*") {
      const end = css.indexOf("*/", i + 2);
      i = end === -1 ? css.length : end + 1;
    } else if (ch === "{") depth += 1;
    else if (ch === "}") {
      depth -= 1;
      if (depth === 0) return i;
    }
  }
  throw new Error("Unbalanced braces in AutoCut CSS.");
};

export const scopeCss = (css, scope = SCOPE) => {
  const source = css.replace(/\/\*[\s\S]*?\*\//g, "");
  let out = "";
  let i = 0;
  while (i < source.length) {
    const open = source.indexOf("{", i);
    if (open === -1) {
      out += source.slice(i);
      break;
    }
    const prelude = source.slice(i, open).trim();
    const end = closing(source, open);
    const body = source.slice(open + 1, end);
    if (prelude.startsWith("@media") || prelude.startsWith("@supports") || prelude.startsWith("@container")) {
      out += `${prelude} {\n${scopeCss(body, scope)}}\n`;
    } else if (prelude.startsWith("@")) {
      // @keyframes, @font-face …: names, not selectors
      out += `${prelude} {${body}}\n`;
    } else {
      const selectors = splitSelectors(prelude).flatMap((s) => scopeSelector(s, scope));
      out += `${[...new Set(selectors)].join(",\n")} {${scaleViewport(body)}}\n`;
    }
    i = end + 1;
  }
  return out;
};
