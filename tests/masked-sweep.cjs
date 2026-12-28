'use strict';
const fs = require('node:fs'), vm = require('node:vm'), assert = require('node:assert/strict');
const ctx = vm.createContext({});
for (const path of ['examples/masked-captures.js','examples/masked-import.js'])
  vm.runInContext(fs.readFileSync(path,'utf8'),ctx);
const check = vm.runInContext('captureReader.check',ctx);
let changed = 0, min = Infinity, max = 0;
const sweep = JSON.parse(fs.readFileSync(0,'utf8'));
for (const [pins,csv,fixed,edit] of sweep) {
  const result = check(pins,csv);
  assert.equal(result.baseline,fixed);
  assert.equal(result.mismatch.length,0);
  assert.equal(result.samples.length,54);
  if (process.argv[2]==='multi') continue;
  assert.deepEqual(JSON.parse(JSON.stringify(result.changes)),fixed?[edit]:[]);
  if (fixed) {
    changed++;
    min = Math.min(min,fixed);
    max = Math.max(max,fixed);
  }
}
if (process.argv[2]==='multi') {
  assert.equal(sweep.length,128);
  console.log('Verified 128 full operand sets including all zeros and signed extremes');
} else {
  assert.equal(sweep.length,3072);
  assert.equal(changed,3060);
  console.log('Single-byte sweep:',sweep.length,'cases,',changed,'changes,',min,'to',max,
            'fixed differences per change, zero with supplied pins');
}
