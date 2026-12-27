'use strict';
const fs=require('node:fs'),vm=require('node:vm'),assert=require('node:assert/strict');
const read=f=>fs.readFileSync(f,'utf8'),html=read('trace-reader.html');
const ids=[...html.matchAll(/ id="(\w+)"/g)].map(m=>m[1]);
const dom=new Map(ids.map(id=>[id,{}]));
assert.equal(dom.size,ids.length);
const el=name=>dom.get('gen'+name);
for(const [key,value] of Object.entries({Speed:'full',Cut:'47',Match:'equal',Fault:'fault',Loss:'ok'})){
  el(key).value=value;
}
const scripts=[...html.matchAll(/<script src="(examples\/generations[^"]+)"/g)].map(m=>read(m[1]));
assert.equal(scripts.length,2);
const data=vm.runInNewContext(scripts.join('\n')+'\ngenerationData',{document:{getElementById:id=>dom.get(id)}});
const svg='examples/generations.svg';
if(process.argv.includes('--write'))fs.writeFileSync(svg,el('Chart').innerHTML+'\n');
assert.equal(read(svg),el('Chart').innerHTML+'\n');
assert.match(read(svg),/Got 29.*Expected 29.*Stale word.*Job 0.*Staged at 37/);
let checked=0;
for(const [speed,last,stage] of [['full',47,37],['paced',95,83]]){
  el('Speed').value=speed;el('Speed').onchange();
  assert.equal(+el('Cut').max,last);
  el('Mid').onclick();
  assert.equal(+el('Time').textContent,25);
  el('First').onclick();
  assert.equal(+el('Cut').value,stage+1);
  el('Last').onclick();
  assert.equal(+el('Cut').value,last);
  assert.equal(data[speed].length,last-5);
  for(const fault of ['clean','fault'])for(const match of ['equal','different'])for(const loss of ['ok','gap']){
    for(const [key,value] of Object.entries({Fault:fault,Match:match,Loss:loss})){
      el(key).value=value;el(key).onchange();
    }
    for(let t=6;t<=last;t++){
      el('Cut').value=String(t);el('Cut').oninput();
      const r=data[speed][t-6],plot=el('Chart').innerHTML;
      const stale=fault==='fault' && t>stage, wrong=stale && match==='different';
      assert.equal(r.cut,t);
      assert.equal(+el('Time').textContent,t);
      assert.doesNotMatch(plot,/undefined|NaN|Infinity|null/);
      assert.equal(plot.includes('Stale word'),stale);
      assert.equal(plot.includes('Mismatch'),wrong);
      assert.equal(plot.includes('Missing byte'),loss==='gap');
      assert.ok(plot.includes('Got '+(wrong?-29:29)+'   ·   Expected 29'));
      assert.ok(plot.includes('Job '+(stale?0:1)+'   ·   Staged at '+(stale?stage:r.fresh)));
      assert.ok(el('CLI').textContent.endsWith('--cut '+t+(speed==='paced'?' --paced':'')+(match==='different'?' --different':'')));
      checked++;
    }
  }
}
console.log(checked,'replacement, operand, staging and recorder choices checked');
