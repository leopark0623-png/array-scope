'use strict';
const assert = require('node:assert/strict');
const fs = require('node:fs');
const predict = require('../examples/read_boundary.js');
const rows = JSON.parse(fs.readFileSync(0,'utf8'));
const seen = new Set();
let pairs = 0;
function compare(x,d,m,keep,actual) {
  const {candidate,...p} = predict(x,d,m,keep);
  p.issue = candidate < x ? candidate : null;
  assert.deepEqual(p,actual);
}
for (const [x,d,m,a,b] of rows) {
  const key = [x,d,m].join('/');
  assert.ok(!seen.has(key));
  seen.add(key);
  try {
    compare(x,d,m,true,a);
    compare(x,d,m,false,b);
  } catch (err) {
    console.error('Reproduce with --read --second',x,'--delay',d,'--mask',m,'and --keep or --slots 3');
    throw err;
  }
  pairs += a.final.length+b.final.length;
}
assert.equal(seen.size, process.argv.includes('--full') ? 2048 : 28);
// Independent ranking boundary for the restricted mask and reset domain.
// With a single exposed reload, invert the last open edge before publication.
for (const [x,d,m,a,b] of rows) {
  const bothOrNeither = x <= 30 || x > 34;
  const slotClock = m === '1' ? x+39 : 4*Math.ceil(x/4)+46;
  const latest = slotClock - 1;
  const lastOpen = latest - ((latest+1) % m.length);
  const firstLoss = lastOpen - 30 + 1;
  if (!bothOrNeither) assert.equal(b.commit,slotClock);
  assert.equal(a.commit > b.commit, !bothOrNeither && d >= firstLoss);
  assert.equal(a.commit === b.commit, !bothOrNeither && m === '1' && d === firstLoss-1);
}
const witness = rows.find(([x,d,m])=>x===31 && d===46 && m==='0001')[3];
for (const mutation of [{reply:78},{commit:79},{issue:null},{stalls:1},{final:[]}]) {
  assert.throws(()=>compare(31,46,'0001',true,{...witness,...mutation}),assert.AssertionError);
}
for (const args of [[22,1,'1',true],[39,1,'1',true],[31,0,'1',true],[31,65,'1',true],
                    [31,1.5,'1',true],[31,1,'0',true],[31,1,'1',1]]) {
  assert.throws(()=>predict(...args),RangeError);
}
console.log(rows.length*2,'layouts checked including',pairs,'final request/reply pairs');
