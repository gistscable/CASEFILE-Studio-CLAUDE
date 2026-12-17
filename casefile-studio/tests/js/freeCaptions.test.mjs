import test from "node:test";
import assert from "node:assert/strict";
import { normaliseFreeCaptions, parseSrt } from "../../web/src/freeCaptions.js";

test("free captions are safe, sorted whole-timeline cues", () => {
  assert.deepEqual(normaliseFreeCaptions([
    { start: 2.25, end: 3, text: "  Later   cue " },
    { start: -2, end: 1, text: "First" },
    { start: 3, end: 2, text: "Backwards" },
    { start: 0, end: 1, text: "" },
  ]), [
    { start: 0, end: 1, text: "First" },
    { start: 2.25, end: 3, text: "Later cue" },
  ]);
});

test("free-caption text removes ASS control characters and caps at six hours", () => {
  assert.deepEqual(normaliseFreeCaptions([
    { start: 0, end: 1, text: "  A\\\\ {styled}   line  " },
    { start: 21_601, end: 21_602, text: "Clamped" },
    { start: 21_599, end: 21_601, text: "At the end" },
  ]), [
    { start: 0, end: 1, text: "A styled line" },
    { start: 21_599, end: 21_600, text: "At the end" },
  ]);
});

test("SRT cues become editable free-edit timeline captions", () => {
  const cues = parseSrt("\uFEFF1\r\n00:00:01,250 --> 00:00:02,600\r\nHello <i>there</i>\r\n\r\n2\n00:00:03.000 --> 00:00:04.000\nAgain");
  assert.deepEqual(cues, [
    { start: 1.25, end: 2.6, text: "Hello there" },
    { start: 3, end: 4, text: "Again" },
  ]);
});
