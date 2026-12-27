'use strict';
const fs = require('node:fs'), vm = require('node:vm'), assert = require('node:assert/strict');
const read=f=>fs.readFileSync(f,'utf8');
const html=read('trace-reader.html');
const nodes=new Map([...html.matchAll(/ id="ss(\w+)"/g)].map(m=>[m[1],{}]));
const get=id=>nodes.get(id);
for(const m of html.matchAll(/<select id="ss(\w+)">(.+?)<\/select>/g)) {
  const opts=[...m[2].matchAll(/<option( selected)?>([^<]+)<\/option>/g)];
  get(m[1]).options=opts.map(o=>o[2]);
  get(m[1]).value=(opts.find(o=>o[1])||opts[0])[2];
}
const scripts=[...html.matchAll(/<script src="(examples\/search_service[^"]+)"/g)].map(m=>read(m[1]));
assert.equal(scripts.length,2);
const data=Array.from(vm.runInNewContext(scripts.join('\n')+'\nserviceSearch',
  {document:{getElementById:id=>get(id.slice(2))}}));
const svg=()=>get('Plot').innerHTML;
const file='examples/service_search.svg';
if(process.argv.includes('--write')) fs.writeFileSync(file,svg()+'\n');
assert.equal(svg()+'\n',read(file));
assert.match(get('Command').textContent,/2 Head 101 1010 4 30 44$/);
let count=0;
for(const id of get('Ids').options) for(const mode of get('Keep').options)
  for(const req of get('Req').options) for(const ret of get('Ret').options) {
    for(const [key,value] of Object.entries({Ids:id,Keep:mode,Req:req,Ret:ret})) {
      get(key).value=value;
      get(key).onchange();
    }
    const group=data.filter(r=>r.ids===+id && r.mode===mode && r.request===req);
    const phases=group.find(r=>r.response===ret).phases;
    const expected=Array.from(phases,v=>[v.single,v.worst,v.misses,v.pairs,v.pair.join(', ')].map(String)).flat();
    assert.deepEqual([...get('Rows').innerHTML.matchAll(/<td>(.*?)<\/td>/g)].map(m=>m[1]),expected);
    const cells=[...svg().matchAll(/rx="5" fill="(#[a-f0-9]+)"\/><text [^>]*>(\d+)<\/text>/g)];
    assert.equal(cells.length,30);
    cells.forEach((c,i)=>{
      const v=group[Math.floor(i/5)].phases[i%5].worst;
      assert.equal(c[1],v<=147?'#83ddce':'#ffbd87');
      assert.equal(+c[2],v);
    });
    const p=phases.findIndex(v=>phases.every(w=>w.worst<=v.worst));
    assert.equal(get('Command').textContent,
      ['python3 -B examples/service_search.py --replay',id,mode,req,ret,p,...phases[p].pair].join(' '));
    assert.ok(get('Result').textContent.includes('adjacent openings — 151 clocks. Best overall — 145 clocks.'));
    get('Best').onclick();
    assert.equal(get('Req').value,'101');
    assert.equal(get('Ret').value,'1010');
    count++;
  }
assert.equal(count,72);
console.log(count,'service schedules and replay commands verified');
