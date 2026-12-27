'use strict';
const assert = require('node:assert/strict');
const fs = require('node:fs'), vm = require('node:vm');
const read = f => fs.readFileSync(f,'utf8');
const html = read('trace-reader.html');
const nodes = new Map([...html.matchAll(/ id="(rd\w+)"/g)].map(m=>[m[1],{}]));
const get = id => nodes.get(id);
for (const m of html.matchAll(/<select id="(rd\w+)">(.+?)<\/select>/g)) {
  const opts = [...m[2].matchAll(/<option( selected)?>([^<]+)<\/option>/g)];
  get(m[1]).value = (opts.find(o=>o[1]) || opts[0])[2];
}
for (const m of html.matchAll(/<input id="(rd\w+)" type="range" min="(-?\d+)" max="(\d+)" value="(\d+)"/g)) {
  get(m[1]).value = m[4];
  assert.deepEqual([+m[2],+m[3]],m[1]==='rdEdge'?[-1,91]:[92,194]);
}
const scripts = [...html.matchAll(/<script src="(examples\/depth_reset[^"]+)"/g)].map(m=>read(m[1]));
assert.equal(scripts.length,2);
const data = vm.runInNewContext(scripts.join('\n')+'\ndepthCases',{document:{getElementById:get}});
const svg = () => get('rdPlot').innerHTML;
const file = 'examples/reset_depth.svg';
if(process.argv.includes('--write')) fs.writeFileSync(file,svg()+'\n');
assert.equal(read(file),svg()+'\n');
assert.match(get('rdVerdict').textContent,/words\) — 2\. Minimum for zero holds — 3\./);
function set(id,value) {
  get(id).value=String(value);
  get(id).oninput();
}
let count=0;
for(const group of data) {
  set('rdPort',group.service ? group.service.join(' / ') : 'Open');
  set('rdRetry',group.retry);
  const all = [1,2,3,4,5,6,7,8];
  const free = all.find(n=>group.cases.every(c=>c[n-1][0]===92));
  for(let edge=-1;edge<=91;edge++) {
    set('rdEdge',edge);
    const c=group.cases[edge+1];
    for(const limit of [92,100,107,121,194]) {
      set('rdLimit',limit);
      const fit = all.filter(n=>c[n-1][1]<=limit).join(', ') || 'none';
      const safe = all.filter(n=>group.cases.every(r=>r[n-1][1]<=limit)).join(', ') || 'none';
      assert.ok(get('rdVerdict').textContent.endsWith('— '+fit+'. Minimum for zero holds — '+(1+c.findIndex(r=>r[0]===92))+'.'));
      assert.ok(get('rdRisk').textContent.includes('— '+safe+'. Minimum for zero holds across these cases — '+free+' words.'));
      assert.ok(svg().includes('Feasible depths '+fit+'.'));
      assert.doesNotMatch(svg(),/NaN|undefined|Infinity/);
      const values = [...get('rdRows').innerHTML.matchAll(/<td>(.*?)<\/td>/g)].map(m=>m[1]);
      assert.deepEqual(values,Array.from(c,([p,j,f,s,r])=>[p-92,f,s,r,p,j,j<=limit?'Yes':'No'].map(String)).flat());
      count++;
    }
  }
}
assert.equal(count,1860);
console.log(count,'reader reset and deadline selections verified');
