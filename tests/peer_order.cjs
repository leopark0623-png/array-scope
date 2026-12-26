'use strict';
const fs=require('node:fs'),vm=require('node:vm'),assert=require('node:assert/strict');
const read=p=>fs.readFileSync(p,'utf8');
const html=read('peer-order.html');
const dom=new Map([...html.matchAll(/ id="(\w+)"/g)].map(m=>[m[1],{}]));
const el=id=>dom.get(id);
const cases=[...html.matchAll(/<option value="(\w+)"/g)].map(m=>m[1]);
const select=el('scenario'), clock=el('clock');
select.value=cases[0];
const scripts=[...html.matchAll(/<script src="([^"]+)"/g)].map(m=>read(m[1]));
assert.equal(scripts.length,2);
const data=vm.runInNewContext(scripts.join('\n')+'\npeerOrderData',{document:{getElementById:el}});
assert.deepEqual(cases.sort(),Object.keys(data).sort());
const chart=()=>el('chart').innerHTML, file='examples/peer_order.svg';
assert.equal(+clock.value,66);
assert.match(el('rows').innerHTML,/Earliest due<\/th><td>P3<\/td><td>P3/);
assert.match(el('rows').innerHTML,/Oldest ready<\/th><td>P0<\/td><td>P0/);
if(process.argv.includes('--write')) fs.writeFileSync(file,chart()+'\n');
assert.equal(read(file),chart()+'\n');
let total=0;
for(const name of cases){
  select.value=name;
  select.onchange();
  const {runs,periods,summary}=data[name];
  for(const [a,b,c] of summary) assert.equal(a+b+c,periods.reduce((n,m)=>n*m));
  const focus=+clock.value;
  assert.equal(+clock.max,Math.max(...runs.map(r=>r.joint))-1);
  for(let t=0;t<=clock.max;t++){
    clock.value=String(t);
    clock.oninput();
    assert.doesNotMatch(chart()+el('rows').innerHTML,/undefined|NaN|Infinity/);
    const rows=el('rows').innerHTML.split('<tr>').slice(1);
    assert.equal(rows.length,3);
    runs.forEach((r,i)=>{
      if(t>=r.joint) return assert.match(rows[i],/Finished/);
      const cells=rows[i].split('<td>').slice(1).map(x=>x.split('</td>')[0]);
      const seq=r.reads.findIndex(v=>v[3]===t);
      if(seq>=0) assert.equal(cells[1],'P'+seq);
      const count=r.reads.filter(v=>v[3]<=t).length-r.reads.filter(v=>v[4]<=t).length;
      assert.equal((cells[3].match(/P/g)||[]).length,count);
      const accepted=r.reads.findIndex(v=>v[4]===t);
      if(accepted>=0) assert.equal(cells[2],'P'+accepted+' accepted');
    });
    if(name==='reset' && t===71) assert.match(rows[0],/T1 stale/);
    if(name==='reuse' && t===69) assert.match(rows[2],/P2 accepted/);
    if(name==='blocked' && t===48) assert.match(rows[2],/<td>P2<\/td>/);
    total++;
  }
  assert.ok(el('next').disabled);
  while(+clock.value){
    const t=+clock.value;
    el('prev').onclick();
    assert.ok(+clock.value<t);
  }
  assert.ok(el('prev').disabled);
  el('next').onclick();
  assert.ok(+clock.value>0);
  el('focusEdge').onclick();
  assert.equal(+clock.value,focus);
}
console.log('Verified',total,'edges across three return policies, event navigation and SVG');
