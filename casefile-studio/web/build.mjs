// Casefile's bundle (npm run build). The same esbuild options as the former
// one-line command, plus one plugin for NyRA AutoCut (v0.6.3):
//
// * AutoCut's own components import "./App.css" and "./index.css". Those are
//   NOT bundled into Casefile's app.css (they style :root, body, button …).
// * Instead `import styles from "autocut-styles"` gives the AutoCut wrapper the
//   same two files scoped under .nyra-autocut (scopeCss.mjs), plus the
//   wrapper's own few rules, as text for AutoCut's shadow root.

import { build } from "esbuild";
import { readFile } from "node:fs/promises";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { scopeCss } from "./src/autocut/scopeCss.mjs";

const here = path.dirname(fileURLToPath(import.meta.url));
const app = path.resolve(here, "..");
const autocutSrc = path.join(app, "autocut", "src");

const autocutStyles = {
  name: "autocut-styles",
  setup(b) {
    // AutoCut's own stylesheet imports: nothing in Casefile's app.css
    b.onResolve({ filter: /\.css$/ }, (args) => {
      const full = path.resolve(args.resolveDir, args.path);
      if (path.dirname(full) === autocutSrc) return { path: full, namespace: "autocut-css-import" };
      return undefined;
    });
    b.onLoad({ filter: /.*/, namespace: "autocut-css-import" }, () => ({ contents: "", loader: "js" }));

    b.onResolve({ filter: /^autocut-styles$/ }, () => ({ path: "autocut-styles", namespace: "autocut-styles" }));
    b.onLoad({ filter: /.*/, namespace: "autocut-styles" }, async () => {
      const files = [
        path.join(autocutSrc, "index.css"),
        path.join(autocutSrc, "App.css"),
      ];
      const scoped = [];
      for (const file of files) scoped.push(scopeCss(await readFile(file, "utf8")));
      const own = await readFile(path.join(here, "src", "autocut", "shadow.css"), "utf8");
      return {
        contents: `${scoped.join("\n")}\n${own}`,
        loader: "text",
        watchFiles: [...files, path.join(here, "src", "autocut", "shadow.css")],
      };
    });
  },
};

await build({
  entryPoints: [path.join(here, "src", "main.jsx")],
  bundle: true,
  minify: true,
  sourcemap: true,
  outfile: path.join(here, "assets", "app.js"),
  loader: { ".woff2": "file" },
  assetNames: "[name]",
  external: ["/assets/*"],
  plugins: [autocutStyles],
  logLevel: "warning",
});
