'use strict';
const assert = require('node:assert/strict'), fs = require('node:fs'), vm = require('node:vm');
const read = path => fs.readFileSync(path,'utf8');
const html = read('trace-reader.html');
const nodes = new Map([...html.matchAll(/ id="(size\w+)"/g)].map(m => [m[1],{}]));
const get = id => nodes.get(id);
const controls = [...html.matchAll(/<select id="(size\w+)">(.+?)<\/select>/g)].map(m => {
  const values = [...m[2].matchAll(/<option( selected)?>(\d+)<\/option>/g)];
  get(m[1]).value = (values.find(v => v[1]) || values[0])[2];
  return [m[1],values.map(v => v[2])];
});
assert.equal(controls.length,4);
const scripts = [...html.matchAll(/<script src="(examples\/size_ring[^"]+)"/g)].map(m => read(m[1]));
assert.equal(scripts.length,2);
const data = vm.runInNewContext(scripts.join('\n')+'\nringSizing',{document:{getElementById:get}});
const svg = () => get('sizeChart').innerHTML;
const file = 'examples/ring_size.svg';
if (process.argv.includes('--write')) fs.writeFileSync(file,svg()+'\n');
assert.equal(svg()+'\n',read(file));
assert.match(get('sizeChoice').textContent,/3 ring words with request 011\./);
let count=0;
function visit(i) {
  if (i < controls.length) {
    const [id,values]=controls[i];
    for(const value of values) {
      get(id).value=value;
      get(id).onchange();
      visit(i+1);
    }
    return;
  }
  const [bits,stage,ret,phase] = controls.map(([id]) => get(id).value);
  const rows = Array.from(data).filter(r => r.bits===+bits && r.stage===+stage && r.response===ret);
  assert.equal(rows.length,3);
  const worst=rows.map(r=>Math.max(...r.phases.map(v=>v.words)));
  const best=Math.min(...worst);
  const expected=rows.flatMap((r,k)=>{
    const v=r.phases[+phase];
    assert.equal(get('sizeChoice').textContent.includes(r.request),worst[k]===best);
    return [v.words,v.finish,v.words-1,v.lost,v.smallerFinish].map(String);
  });
  assert.deepEqual([...get('sizeRows').innerHTML.matchAll(/<td>(.*?)<\/td>/g)].map(m=>m[1]),expected);
  assert.doesNotMatch(svg(),/undefined|NaN|Infinity/);
  assert.ok(svg().includes('Best worst case '+best+'.'));
  assert.ok(get('sizeChoice').textContent.includes('is '+(best+Number(stage))*4+' bytes'));
  count++;
}
visit(0);
assert.equal(count,120);
console.log(count,'ring sizing selections verified');
