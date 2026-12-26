'use strict';
const fs = require('node:fs'), vm = require('node:vm'), assert = require('node:assert/strict');
const read = name => fs.readFileSync(name, 'utf8');
const html = read('trace-reader.html');
const nodes = new Map([...html.matchAll(/ id="([\w-]+)"/g)].map(m => [m[1], {}]));
const get = id => nodes.get(id);
const pick = get('pathCase'), slider = get('pathStep');
const choices = [...html.match(/id="pathCase">([^]*?)<\/select>/)[1].matchAll(/option value="(\d+)"/g)];
pick.value = choices[0][1];
slider.value = html.match(/id="pathStep"[^>]*value="(\d+)"/)[1];
const scripts = [...html.matchAll(/<script src="(examples\/retry_path[^"]*)"/g)].map(m=>read(m[1]));
assert.equal(scripts.length, 2);
const data = vm.runInNewContext(scripts.join('\n')+'\nretryPath', {document:{getElementById:get}});
const plot = () => get('pathChart').innerHTML;
const file = 'examples/retry_path.svg';
assert.match(plot(), /343 → 329 clocks    \(-14\)/);
assert.match(plot(), /378 → 343 clocks    \(-35\)/);
assert.match(get('pathStatus').textContent, /edge 142.*after cancellation/);
if (process.argv.includes('--write')) fs.writeFileSync(file, plot()+'\n');
assert.equal(read(file), plot()+'\n');
let count = 0;
for (const [,value] of choices) {
  pick.value = value;
  pick.onchange();
  const {states, steps} = data.paths[Number(value)];
  assert.equal(Number(slider.max), steps.length);
  const changes = steps.filter(s => s.delta.some(Boolean)).map(s => s.edge);
  for (const t of [...changes, changes[0]]) {
    assert.ok(plot().includes('edge '+t+' on joint'));
    get('pathNext').onclick();
  }
  steps.forEach((step,j) => {
    slider.value = String(j+1);
    slider.oninput();
    const a = states[j], b = states[j+1];
    assert.doesNotMatch(plot(), /NaN|Infinity|undefined/);
    assert.ok(plot().includes(a.clocks[2]+' → '+b.clocks[2]+' clocks'));
    assert.ok(get('pathStatus').textContent.includes('edge '+step.edge+','));
    const full = states.at(-1).clocks[2];
    assert.ok(plot().includes((full-step.guarded[2])+' → '+full+' clocks'));
    assert.ok(get('pathGuarded').textContent.includes('takes '+(full-step.guarded[2])+' clocks'));
    const cells = [...get('pathRows').innerHTML.matchAll(/<td>(\d+) → (\d+)<\/td>/g)];
    assert.equal(cells.length, 16);
    cells.forEach(([,before,after], i) => {
      const k = ['append','issue','reply','send'][i%4];
      assert.equal(Number(before), a[k][i>>2]);
      assert.equal(Number(after), b[k][i>>2]);
    });
    count++;
  });
}
assert.equal(count, 71);
console.log('Verified 71 guard decisions, navigation and exported plot');
