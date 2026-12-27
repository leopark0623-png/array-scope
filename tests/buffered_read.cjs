'use strict';
const fs = require('node:fs'), vm = require('node:vm'), assert = require('node:assert/strict');
const read = path => fs.readFileSync(path,'utf8');
const html = read('trace-reader.html');
const nodes = new Map([...html.matchAll(/ id="(br\w+)"/g)].map(m => [m[1],{}]));
const get = id => nodes.get(id);
const slider = get('brDelay');
slider.value = html.match(/id="brDelay" min="1" max="128" value="(\d+)"/)[1];
const scripts = [...html.matchAll(/<script src="(examples\/buffered_read[^"]+)"/g)].map(m => read(m[1]));
assert.equal(scripts.length,2);
const rows = vm.runInNewContext(scripts.join('\n')+'\nbufferedReads',{document:{getElementById:get}});
const file = 'examples/buffered_read.svg';
const svg = () => get('brPlot').innerHTML;
if (process.argv.includes('--write')) fs.writeFileSync(file,svg()+'\n');
assert.equal(svg()+'\n',read(file));
assert.equal(rows.length,128);
for (const [i,pair] of rows.entries()) {
  slider.value = String(i+1);
  slider.oninput();
  const gain = Math.max(0,Math.min(13,54-i));
  assert.equal(get('brValue').textContent,(i+1)+' clocks');
  assert.ok(get('brNote').textContent.includes('13 clocks to publish and '+gain+' to finish.'));
  assert.ok(svg().includes('joint completion '+gain+'.</title>'));
  assert.doesNotMatch(svg(),/NaN|undefined|Infinity/);
  const cells = [...get('brRows').innerHTML.matchAll(/<td>(.*?)<\/td>/g)].map(m => m[1]);
  assert.deepEqual(cells,Array.from(pair,(r,k) => [r.arrival,r.reset,r.retire,
    k ? 'Accepted' : 'Discarded',k ? '-53, -5' : 'Empty',r.publish,r.finish].map(String)).flat());
}
console.log('128 delay selections checked');
