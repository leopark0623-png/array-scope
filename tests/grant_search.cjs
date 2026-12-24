'use strict';
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const {execFileSync} = require('node:child_process');
const root = path.resolve(__dirname, '..');
const read = f => fs.readFileSync(path.join(root, 'examples', f), 'utf8');
const {studies, firstDifference, stimulus} = vm.runInNewContext(
  read('grant_tree.js') + read('grant_lookup.js') + '\n({studies, firstDifference, stimulus})');
const reports = JSON.parse(read('grant_search.json'));
const full = process.argv.includes('--exhaustive');
assert.equal(studies.length, 2);

for (const study of studies) {
  const report = reports.find(r => r.delay === study.delay);
  const grants = Array.from(study.grants);
  assert.deepEqual(grants, Array.from({length:study.idle}, (_,t)=>t).filter(t=>[0,3].includes(t%5)));
  assert.equal(stimulus(study, []), report.baseline);
  const winners = [];
  let total = 0;
  for (let size = 0; size <= 4; size++) {
    const expected = full && execFileSync(path.join(root, 'build', 'grant-oracle'),
      [String(study.delay), String(size), '--edges'], {encoding:'utf8', maxBuffer:12*1024*1024});
    let pos = 0;
    const hist = {}, chosen = [];
    function enumerate(start) {
      if (chosen.length < size) {
        for (let i=start; i<grants.length; i++) {
          chosen.push(grants[i]);
          enumerate(i+1);
          chosen.pop();
        }
        return;
      }
      const edge = firstDifference(study, chosen);
      if (full) {
        const end = expected.indexOf('\n',pos);
        assert(end > pos);
        const oracle = Number(expected.slice(pos,end));
        if (oracle !== edge) assert.fail('disagreement at '+stimulus(study,chosen));
        pos = end+1;
      }
      total++;
      hist[edge] = (hist[edge] || 0)+1;
      if (edge === -1) winners.push(chosen.slice());
      else assert(study.samples[edge]);
    }
    enumerate(0);
    if (full) assert.equal(pos, expected.length);
    assert.deepEqual(hist,report.histogram[size]);
    const near = report.closest[size];
    assert.equal(firstDifference(study,near.peaks),near.edge);
    assert.equal(near.edge, Math.max(...Object.keys(hist).map(Number)));
  }
  assert.equal(total,report.total);
  assert.deepEqual(winners,report.matches);
  assert.equal(winners.length,54);
  console.log(study.delay,total,'schedules',winners.length,'matches',full?'C++ checked':'lookup checked');
}
