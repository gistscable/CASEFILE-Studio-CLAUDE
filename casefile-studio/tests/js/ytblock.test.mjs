// Run from casefile-studio/: node --test tests/js/ytblock.test.mjs
import test from "node:test";
import assert from "node:assert/strict";
import { blockedKind, blockedCount, blockedText, looksLikeCookies } from "../../web/src/ytblock.js";

test("YouTube's bot check is told apart from other failures", () => {
  assert.equal(blockedKind({ error: "YouTube blocked this download: it asked to confirm you're not a bot." }), "blocked");
  assert.equal(blockedKind({ error: "yt-dlp: ERROR: [youtube] x: Sign in to confirm you’re not a bot. Use --cookies" }), "blocked");
  assert.equal(blockedKind({ error: "Not tried: YouTube is blocking downloads from this connection right now" }), "skipped");
  assert.equal(blockedKind({ error: "yt-dlp: Video unavailable" }), null);
  assert.equal(blockedCount([{ error: "YouTube blocked this download" }, { error: "x" }, { error: "Not tried: YouTube is blocking" }]), 2);
  assert.equal(blockedText({ error: "Not tried: YouTube is blocking" }), "Not tried · YouTube was blocking");
});

test("a cookies.txt is recognised", () => {
  assert.ok(looksLikeCookies("# Netscape HTTP Cookie File\n.youtube.com\tTRUE\t/\tTRUE\t1999999999\tSID\tabc\n"));
  assert.ok(!looksLikeCookies("hello"));
  assert.ok(!looksLikeCookies(".example.com\tTRUE\t/\tTRUE\t1\tSID\tabc\n"));
});
