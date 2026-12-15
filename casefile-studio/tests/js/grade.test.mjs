// v0.5.5 The live preview's colour grade uses the same maths as the export (grading.py).
// Reference values computed with grading.tone / grading.apply_sliders.
import test from "node:test";
import assert from "node:assert/strict";
import { tone, normaliseGrade, gradeIsActive, gradeSteps, applySteps, gradesFor, stepsKey } from "../../web/src/grade.js";

const G = { exposure: 25, contrast: 35, highlights: -30, shadows: 25, temperature: 30, tint: -15, saturation: 20 };
const H = { contrast: -40, exposure: -20 };
const XS = [0, 0.1, 0.25, 0.5, 0.75, 0.9, 1];
const PY = {
  G: [[0.0, 0.115251, 0.291276, 0.596525, 0.902034, 1.0, 1.0], [0.0, 0.113187, 0.286962, 0.588443, 0.890964, 1.0, 1.0], [0.0, 0.106717, 0.27342, 0.563057, 0.855617, 1.0, 1.0]],
  H: [[0.1, 0.166471, 0.273379, 0.451559, 0.629739, 0.736647, 0.807919]],
};

const close = (a, b, eps, what) => assert.ok(Math.abs(a - b) <= eps, `${what}: ${a} vs ${b}`);

test("tone curves match the export's", () => {
  for (let c = 0; c < 3; c++) XS.forEach((x, i) => close(tone(x, G, c), PY.G[c][i], 1e-5, `G ch${c} x=${x}`));
  XS.forEach((x, i) => close(tone(x, H, 1), PY.H[0][i], 1e-5, `H x=${x}`));
});

test("the preview's filter steps reproduce the export's sliders (without vibrance)", () => {
  const steps = gradeSteps([normaliseGrade(G)]);
  const want = [[1.0, 0.196925, 0.051386], [0.292113, 0.723137, 0.964122], [0.598164, 0.588466, 0.558003]];
  [[0.9, 0.2, 0.1], [0.3, 0.6, 0.8], [0.5, 0.5, 0.5]].forEach((rgb, i) =>
    applySteps(rgb, steps).forEach((v, c) => close(v, want[i][c], 0.01, `colour ${i} ch${c}`)));
});

test("a neutral grade is nothing", () => {
  assert.equal(normaliseGrade({ exposure: 0, lut_strength: 100 }), null);
  assert.equal(normaliseGrade(null), null);
  assert.equal(gradeSteps([]).length, 0);
  assert.equal(gradeIsActive({ sharpness: 10 }), true);
});

test("values are clamped and a LUT must belong to the project", () => {
  const g = normaliseGrade({ exposure: 400, saturation: "-12.4", lut: "abcdefabcdef" }, ["123456123456"]);
  assert.equal(g.exposure, 100);
  assert.equal(g.saturation, -12);
  assert.equal(g.lut, null);
});

test("project grade then clip grade; a LUT preview becomes a table and a matrix", () => {
  const lut = { id: "abcdefabcdef", preview: { r: [0, 0.6, 1], g: [0, 0.5, 1], b: [0, 0.4, 1], matrix: [1, 0, 0, 0, 1, 0, 0, 0, 1] } };
  const project = { grade: { exposure: 10 }, luts: [lut] };
  const scene = { grade: { lut: lut.id, lut_strength: 50 } };
  const grades = gradesFor(project, scene);
  assert.equal(grades.length, 2);
  const steps = gradeSteps(grades, project.luts);
  assert.ok(steps[0].table && steps[1].table && steps[2].matrix);
  // half strength: mid-grey red goes halfway to 0.6
  close(applySteps([0.5, 0.5, 0.5], [steps[1]])[0], 0.55, 1e-6, "LUT strength");
  assert.match(stepsKey(steps), /^cfg[0-9a-z]+$/);
  assert.notEqual(stepsKey(steps), stepsKey(gradeSteps([grades[0]])));
});
