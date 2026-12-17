// Casefile bridge to NyRA AutoCut's scene planner.
//
// The desktop app runs scenePlannerCore.js inside Electron's main process.
// Casefile runs the very same file with Node, so the scene count and every
// boundary are exactly the desktop app's (no Python re-implementation).
//
// Input  (stdin, JSON):
//   {"op": "plan",   "srt": "<srt text>", "script": "<script text>"}
//   {"op": "export", "captions": [...],   "ranges": [...]}
// Output (stdout, JSON):
//   plan   -> {"success": true, "captions": [...], "scenes": [...]}
//   export -> {"success": true, "srt": "...", "manifest": {...}, "sceneCount": N}
//   error  -> {"success": false, "message": "..."}

import {
  parseSrt,
  planScenes,
  scenesToManifest,
  scenesToSrt,
  validateSceneRanges,
} from "../src/scenePlannerCore.js";

const readStdin = async () => {
  const chunks = [];
  for await (const chunk of process.stdin) {
    chunks.push(chunk);
  }
  return Buffer.concat(chunks).toString("utf8");
};

const run = (request) => {
  if (request.op === "plan") {
    const captions = parseSrt(String(request.srt ?? ""));
    const scenes = planScenes({
      captions,
      script: String(request.script ?? ""),
    });
    return { success: true, captions, scenes };
  }

  if (request.op === "export") {
    const scenes = validateSceneRanges(request.captions, request.ranges);
    return {
      success: true,
      srt: scenesToSrt(scenes),
      manifest: scenesToManifest(scenes),
      sceneCount: scenes.length,
    };
  }

  throw new Error(`Unknown planner operation: ${request.op}`);
};

try {
  const request = JSON.parse(await readStdin());
  process.stdout.write(JSON.stringify(run(request)));
} catch (error) {
  process.stdout.write(
    JSON.stringify({
      success: false,
      message: error instanceof Error ? error.message : String(error),
    })
  );
}
