'use strict';
const fs = require('node:fs'), vm = require('node:vm'), assert = require('node:assert/strict');
const ctx = vm.createContext({});
for (const path of ['examples/masked-captures.js','examples/masked-import.js'])
  vm.runInContext(fs.readFileSync(path,'utf8'),ctx);
const check = vm.runInContext('captureReader.check',ctx);
const traces = JSON.parse(fs.readFileSync(0,'utf8'));
const zero = process.argv[2]==='zero';
const original = vm.runInContext('captureExamples.clean',ctx).trim().split('\n').slice(1);
function fixedErrors(mask, csv) {
  const records = csv.trim().split('\n').slice(1);
  let step=0, total=0;
  for (let t=0;t<=mask.length;t++) {
    if (t && mask[t-1]==='1') step++;
    for(let p=0;p<9;p++){
      const a=original[9*step+p], b=records[9*t+p];
      if (a.slice(a.indexOf(','))!==b.slice(b.indexOf(','))) total++;
    }
  }
  return total;
}
const totals = {early:0,late:0,final:0,advances:0,movement:0,originSum:0,allSums:0,validOnly:0};
assert.equal(Object.keys(traces).length,924);
for (const [mask,[drive,csv]] of Object.entries(traces)) {
  const clean = check(drive,csv,true);
  assert.equal(clean.mismatch.length+clean.movement.length,0);
  assert.equal(clean.changes.length,zero?12:0);
  assert.equal(clean.baseline,fixedErrors(mask,csv));
  assert.equal(clean.samples.length,9*(mask.length+1));
  assert.equal(clean.schedule.map(e=>({reset:'R',advance:'1',hold:'0'})[e.kind]).join(''),'R'+mask);
  for (const [t,e] of clean.schedule.entries())
    assert.equal(e.step,mask.slice(0,t).replaceAll('0','').length);

  // Read an actual neighboring C++ trace against this drive. Exchange an
  // advance and a hold without changing the order of the operands.
  for (let i=0;i<mask.length-1;i++) {
    if (mask[i]===mask[i+1]) continue;
    const early = mask[i]==='0';
    const neighbor = mask.slice(0,i)+mask[i+1]+mask[i]+mask.slice(i+2);
    const trial = check(drive,traces[neighbor][1],true);
    const t = i+1, held = early?t:t+1;
    assert.ok(trial.mismatch.length>0);
    assert.ok(trial.mismatch.every(s=>s.clock===t));
    assert.equal(trial.movement.length,trial.mismatch.length);
    assert.ok(trial.movement.every(s=>s.clock===held));
    assert.equal(trial.baseline,fixedErrors(mask,traces[neighbor][1]));
    const before = clean.samples.slice(9*i,9*i+9);
    const after = clean.samples.slice(9*(i+2),9*(i+3));
    for (let p=0;p<9;p++) {
      const sample = trial.samples[9*t+p];
      assert.deepEqual(sample.got,(early?after:before)[p].got);
      assert.deepEqual(sample.differences,trial.samples[9*held+p].moved);
    }
    totals[early?'early':'late']++;
    totals.final += Number(trial.counts.at(-1)>0);
    totals.advances += Number(trial.mismatch.some(s=>mask[s.clock-1]==='1'));
    totals.movement += Number(trial.movement.length>0);
    totals.allSums += Number(trial.mismatch.some(s=>s.differences.includes('sum')));
    totals.validOnly += Number(trial.mismatch.some(s=>s.differences.some(field=>field.endsWith('_valid'))));
    if (zero) assert.ok(trial.mismatch.every(s=>s.differences.every(field=>field.endsWith('_valid'))));
    totals.originSum += Number(trial.mismatch.some(s=>s.pe==='(0,0)' && s.differences.includes('sum')));
  }
}
console.log(process.argv[2],'924 schedules, directed swaps',totals);
assert.deepEqual(totals,{early:2310,late:2310,final:0,advances:2310,movement:4620,
                         originSum:zero?0:2772,allSums:zero?0:4620,validOnly:4620});
