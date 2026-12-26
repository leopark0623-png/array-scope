'use strict';
const fs = require('node:fs'), vm = require('node:vm'), assert = require('node:assert/strict');
const read = p => fs.readFileSync(p, 'utf8');
const html = read('trace-reader.html');
const nodes = new Map([...html.matchAll(/ id="([\w-]+)"/g)].map(m=>[m[1], {}]));
const get = id => nodes.get(id);
function options(id) {
  const select = html.split('id="'+id+'">')[1].split('</select>')[0];
  const items = [...select.matchAll(/<option( selected)?(?: value="(\d+)")?>([^<]+)<\/option>/g)];
  const values = items.map(m=>m[2]??m[3]);
  get(id).value = values[Math.max(0, items.findIndex(m=>m[1]))];
  return values;
}
const ids = options('coolIDs'), groups = options('coolGroup'), examples = options('coolExample');
const scripts = [...html.matchAll(/<script src="(examples\/cooldown[^"]*)"/g)].map(m=>read(m[1]));
assert.equal(scripts.length, 2);
const data = vm.runInNewContext(scripts.join('\n')+'\ncooldownStudy', {document:{getElementById:get}});
const file = 'examples/cooldown.svg', plot = () => get('coolChart').innerHTML;
assert.match(get('coolSummary').textContent, /898 fewer/);
assert.match(get('coolInput').textContent, /Reset edges 62, 70$/);
if (process.argv.includes('--write')) fs.writeFileSync(file,plot()+'\n');
assert.equal(read(file),plot()+'\n');
let count = 0;
for (const id of ids) {
  get('coolIDs').value = id;
  get('coolIDs').onchange();
  const study = data[id];
  for (let i=0;i<4;i++) {
    for (const key of ['total','matrix','waits','wasted','regret','count','faster','slower']) {
      assert.equal(study[0].stats[i][key], study.slice(1,4).reduce((n,g)=>n+g.stats[i][key],0));
    }
    for (const key of ['worst','peak']) {
      assert.equal(study[0].stats[i][key], Math.max(...study.slice(1,4).map(g=>g.stats[i][key])));
    }
  }
  for (const group of groups) {
    get('coolGroup').value=group;
    get('coolGroup').onchange();
    const {stats,examples:cases} = study[group];
    assert.doesNotMatch(plot(), /NaN|Infinity|undefined/);
    assert.ok(plot().includes('for '+id+' IDs'));
    const gaps = [...plot().matchAll(/>(\d+) clocks<\/text>/g)].map(m=>Number(m[1]));
    assert.deepEqual(gaps,Array.from(stats,s=>s.worst));
    const worst = cases[2].results.map(s=>s[0]);
    assert.equal(worst[3]-Math.min(...worst),stats[3].worst);
    for (const value of examples) {
      get('coolExample').value=value;
      get('coolExample').onchange();
      const row = cases[value];
      assert.ok(get('coolInput').textContent.endsWith(row.resets.join(', ')));
      const cells = [...get('coolResults').innerHTML.matchAll(/<td>(\d+)<\/td>/g)].map(m=>Number(m[1]));
      assert.deepEqual(cells,Array.from(row.results.flat()));
      count++;
    }
  }
}
assert.equal(count,45);
console.log('Checked 45 cooldown selections, group totals, worst gaps and exported plot');
