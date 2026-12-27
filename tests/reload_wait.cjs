'use strict';
const fs=require('node:fs'),vm=require('node:vm'),assert=require('node:assert/strict');
const read=f=>fs.readFileSync(f,'utf8'),html=read('trace-reader.html');
const ids=[...html.matchAll(/ id="(\w+)"/g)].map(m=>m[1]);
const dom=new Map(ids.map(id=>[id,{}]));
assert.equal(dom.size,ids.length);
const el=name=>dom.get('rw'+name);
el('Policy').value='2';
const scripts=[...html.matchAll(/<script src="(examples\/reload_wait[^"]+)"/g)].map(m=>read(m[1]));
assert.equal(scripts.length,2);
const cases=vm.runInNewContext(scripts.join('\n')+'\nreloadWaitCases',{document:{getElementById:id=>dom.get(id)}});
assert.equal(cases.length,106);
assert.equal(new Set(cases.map(([m,o])=>m+'-'+o)).size,106);
const chart=()=>el('Chart').innerHTML;
const file='examples/reload_wait.svg';
if(process.argv.includes('--write'))fs.writeFileSync(file,chart()+'\n');
assert.equal(read(file),chart()+'\n');
assert.match(chart(),/101000.*\+6 clocks.*Base -6.*Alignment \+12.*Contention 0/);
assert.match(el('Table').innerHTML,/168<\/td><td>171<\/td><td>174<\/td><td>174/);
el('Even').onclick();
assert.match(chart(),/100100.*-6 clocks.*Alignment 0/);
el('Reverse').onclick();
assert.match(chart(),/Evict older vs Evict younger.*-6 clocks.*>277<.*>271</);
let wins=0;
for(const [index,[mask,old,reset,runs,details]] of cases.entries()){
  el('Case').value=String(index);
  el('Case').onchange();
  assert.doesNotMatch(chart(),/undefined|NaN|Infinity/);
  assert.ok(el('Setup').textContent.includes('reset edge '+reset+' '));
  assert.ok(el('Command').textContent.endsWith(old?'--case '+mask+' '+old:'--reverse'));
  if(old){
    assert.deepEqual(runs[0],runs[1]);
    assert.ok(runs[2][0]<runs[3][0]);
    assert.equal(Math.abs(runs[2][0]-runs[0][0]),6);
    if(runs[2][0]<runs[0][0])wins++;
  }
  for(const [k,run] of runs.entries()){
    el('Policy').value=String(k);
    el('Policy').onchange();
    assert.ok(el('Path').textContent.startsWith(run[4]));
    if(details){
      const cells=[...el('Table').innerHTML.matchAll(/<td>(\d+)<\/td>/g)].map(m=>+m[1]);
      assert.deepEqual(cells,Array.from(details[k].flat()));
      for(let j=1;j<=3;j++)assert.equal(run[j],details[k].reduce((s,r)=>s+r[j+1]-r[j],0));
    }else assert.match(el('Table').innerHTML,/command/);
  }
}
assert.equal(wins,31);
el('Uneven').onclick();
assert.equal(read(file),chart()+'\n');
console.log('106 schedules, four policy views each');
