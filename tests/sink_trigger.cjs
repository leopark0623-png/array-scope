'use strict';
const fs = require('node:fs'), vm = require('node:vm'), assert = require('node:assert/strict');
const read = p => fs.readFileSync(p,'utf8');
const html = read('sink-trigger.html');
const dom = new Map([...html.matchAll(/ id="(\w+)"/g)].map(m => [m[1],{}]));
const el = id => dom.get(id);
el('depth').value = '5';
el('pinned').checked = true;
const scripts = [...html.matchAll(/<script src="([^"]+)"/g)].map(m => read(m[1]));
assert.equal(scripts.length,2);
const data = vm.runInNewContext(scripts.join('\n')+'\nsinkTrigger',{document:{getElementById:el}});
const svg = 'examples/sink_trigger.svg';
if (process.argv.includes('--write')) fs.writeFileSync(svg,el('plot').innerHTML+'\n');
assert.equal(read(svg),el('plot').innerHTML+'\n');
assert.match(el('plot').innerHTML,/128 \/ 192/);
assert.match(el('rows').innerHTML,/Clocks 13–22 omitted.*0x21 · sent.*0x00 · sent/);
assert.match(el('story').textContent,/Reset pinned.*26/);
el('held').onclick();
assert.match(el('story').textContent,/Parity misses/);
assert.match(el('rows').innerHTML,/Reset \+ Trigger.*0x84 · held.*0x21 · held/);
assert.equal(data.pairs,552);
assert.equal(data.hits.length,192);
assert.equal(data.hits.filter(h => h.parity < 0).length,21);

const probes = vm.runInNewContext(read('examples/sink_probes-data.js')+'\nsinkProbes');
const keys = new Set();
for (const [i,h] of data.hits.entries()) {
  keys.add([h.group,h.fault,h.reset].join('/'));
  const probe = probes.runs[h.group][h.fault][h.reset];
  const [t,a,b] = probe.rows.find(r => r[1]!==r[2]);
  assert.deepEqual([h.first,h.expected.at(-1),h.actual],[t,a,b]);
  for (const depth of Array.from({length:14},(_,j)=>j+2)) {
    for (const pinned of [true,false]) {
      el('case').value = String(i);
      el('depth').value = String(depth);
      el('pinned').checked = pinned;
      el('case').onchange();
      const rows = el('rows').innerHTML;
      const clocks = [...rows.matchAll(/<tr class="[^"]*"><td>(\d+)<\/td>/g)].map(m=>Number(m[1]));
      const expected = Array.from({length:t+1},(_,j)=>j).slice(pinned ? 1-depth : -depth);
      if (pinned && !expected.includes(h.reset)) expected.unshift(h.reset);
      assert.deepEqual(clocks,expected);
      assert.equal(rows.includes('Reset'),expected.includes(h.reset));
      assert.ok(!/undefined|NaN/.test(rows));
    }
  }
}
assert.equal(keys.size,192);
el('delay').onclick();
el('depth').value = '14';
el('depth').oninput();
assert.match(el('result').textContent,/190 of 192/);
assert.match(el('story').textContent,/overwritten/);
el('pinned').checked = true;
el('pinned').onchange();
assert.match(el('result').textContent,/192 of 192/);
console.log('Sink trigger: 192 traces × 14 budgets × 2 policies agree with chronological slicing');
