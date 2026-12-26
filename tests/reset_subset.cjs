'use strict';
const fs = require('node:fs'), vm = require('node:vm'), assert = require('node:assert/strict');
const read = p => fs.readFileSync(p, 'utf8');
const html = read('trace-reader.html');
const nodes = new Map([...html.matchAll(/ id="([\w-]+)"([^>]*)>/g)].map(m =>
  [m[1], {checked: m[2].includes('checked')}]));
const get = id => nodes.get(id);
const scripts = [...html.matchAll(/<script src="(examples\/reset_subset[^"]*)"/g)].map(m => read(m[1]));
assert.equal(scripts.length, 2);
const data = vm.runInNewContext(scripts.join('\n') + '\nresetStudy', {document: {getElementById:get}});
const plot = () => get('subsetChart').innerHTML;
const file = 'examples/reset_subset.svg';
if (process.argv.includes('--write')) fs.writeFileSync(file, plot()+'\n');
assert.equal(read(file), plot()+'\n');
assert.match(get('subsetStatus').textContent, /^Match · Resets at 19, 67, 136, 143/);
const baseline = plot();
for (let mask=0; mask<16; mask++) {
  const edges = data.inputs.resets.filter((t, i) => {
    const box = get('edge'+t);
    box.checked = !!(mask & (1<<i));
    box.onchange();
    return box.checked;
  });
  const index = data.rows.findIndex(r => r.edges.join() === edges.join());
  const match = [2, 3, 15].includes(mask);
  const row = data.rows[index];
  assert.equal(row.match, match);
  assert.equal(get('subsetStatus').textContent.startsWith('Match'), match);
  assert.ok(plot().includes('Selected resets: '+(edges.join(', ') || 'none')+'</title>'));
  assert.equal(plot().match(/>YES</g).length, 3);
  assert.equal(plot().match(/<circle /g).length, 64);
  const selected = plot().split('<rect ')[index+2].split('</g>')[0];
  assert.match(selected, /rx="5" fill="#103345"/);
  const diff = [...selected.matchAll(/>([+-]?\d+)<\/text>/g)].map(m => Number(m[1]));
  assert.deepEqual(diff.slice(0,3), Array.from(row.clocks[1], (x,i) => x-row.clocks[0][i]));
  const events = [...get('subsetEvents').innerHTML.matchAll(/<td>(\d+) → (\d+)<\/td>/g)];
  assert.equal(events.length, 8);
  events.forEach(([, t, d], j) => {
    const i = j >> 2, k = j % 4;
    assert.equal(Number(t), row.issues[i][k]);
    assert.equal(Number(d), row.deliveries[i][k]);
    assert.ok(Number(t) < Number(d));
    assert.equal(Number(d) % 7, 6);
    if (k === 3) assert.equal(Number(d) + 1, row.clocks[i][1]);
  });
  const cells = [...get('subsetRows').innerHTML.matchAll(/<td>(\d+)<\/td>/g)].map(m => Number(m[1]));
  assert.deepEqual(cells, Array.from(row.clocks.flat()));
}
get('subsetMin').onclick();
assert.match(get('subsetStatus').textContent, /^Match · Resets at 67 ·/);
get('subsetSeed').onclick();
assert.equal(plot(), baseline);
console.log('Verified all 16 selections, both presets and the exported plot');
