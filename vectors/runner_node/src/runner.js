#!/usr/bin/env node
// Node conformance runner: checks the koppa core (src/koppa.js) against the
// shared vectors in ../vectors (manifest.json + per-op case files).
// Exit 0 iff every case passes (exact rational, or within per-case tol).
"use strict";

const fs = require("fs");
const path = require("path");
const { runOp, compare } = require("./koppa");

const vectorsDir = process.argv[2]
  || path.resolve(__dirname, "..", ".."); // src/.. = runner_node, ../.. = vectors

const manifest = JSON.parse(fs.readFileSync(path.join(vectorsDir, "manifest.json"), "utf8"));
const cases = [];
for (const rel of manifest.cases) {
  cases.push(...JSON.parse(fs.readFileSync(path.join(vectorsDir, rel), "utf8")));
}

let passed = 0, failed = 0;
for (const tc of cases.sort((a, b) => (a.id < b.id ? -1 : a.id > b.id ? 1 : 0))) {
  let got;
  try {
    got = runOp(tc.op, tc.args);
  } catch (e) {
    failed++;
    console.log(`FAIL  ${tc.id}  (op=${tc.op} args=${JSON.stringify(tc.args)})`);
    console.log(`  threw: ${e.message}`);
    continue;
  }
  if (compare(got, tc.expect, tc.tol)) {
    passed++;
  } else {
    failed++;
    console.log(`FAIL  ${tc.id}  (op=${tc.op} args=${JSON.stringify(tc.args)})`);
    console.log(`  got:  ${JSON.stringify(got)}`);
    console.log(`  want: ${JSON.stringify(tc.expect)}`);
  }
}

console.log(`\n${passed}/${cases.length} Node vector cases pass`);
if (failed) {
  console.log("NODE VECTORCHECK FAILED");
  process.exit(1);
}
console.log("node vectorcheck exit 0");
