// Casefile image build check for NyRA AutoCut: download Remotion's headless
// Chrome for this machine (amd64 or arm64) into the runtime's node_modules,
// then start it and load a page, so `docker build` says plainly whether
// AutoCut can render on this architecture. Prints the executable's path.
//
//   node autocut/server/check-browser.mjs <runtime node_modules>

import { createRequire } from "node:module";
import { existsSync, readdirSync, statSync } from "node:fs";
import path from "node:path";

const modules = path.resolve(process.argv[2] || "node_modules");
const require = createRequire(path.join(modules, "noop.js"));
const { ensureBrowser, openBrowser } = require("@remotion/renderer");

// Remotion caches its browser under the nearest package.json's node_modules:
// run from the runtime folder so it lands in <modules>/.remotion.
process.chdir(path.dirname(modules));

const find = (dir) => {
  if (!existsSync(dir)) return null;
  for (const name of readdirSync(dir)) {
    const full = path.join(dir, name);
    const info = statSync(full);
    if (info.isDirectory()) {
      const found = find(full);
      if (found) return found;
    } else if (["chrome-headless-shell", "headless_shell", "chrome"].includes(name) && info.mode & 0o111) {
      return full;
    }
  }
  return null;
};

const given = process.env.NYRA_BROWSER_EXECUTABLE;
const status = given ? "given" : await ensureBrowser({ logLevel: "warn" });
const executable = given || find(path.join(modules, ".remotion"));
if (!executable) {
  console.error("AutoCut: Remotion did not leave a headless Chrome in", path.join(modules, ".remotion"), status);
  process.exit(1);
}
const browser = await openBrowser("chrome", {
  browserExecutable: executable,
  chromiumOptions: {},
  logLevel: "warn",
});
const page = await browser.newPage({
  context: () => null,
  logLevel: "warn",
  indent: false,
  pageIndex: 0,
  onBrowserLog: null,
  onLog: () => {},
});
await page.close?.();
await browser.close({ silent: true });
console.log(`AutoCut headless Chrome ready (${process.platform}-${process.arch}): ${executable}`);
