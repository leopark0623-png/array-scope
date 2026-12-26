'use strict';
const fs=require('node:fs'), vm=require('node:vm'), assert=require('node:assert/strict');
const read=p=>fs.readFileSync(p,'utf8');
const html=read('peer-window.html');
const nodes=new Map([...html.matchAll(/ id="(\w+)"/g)].map(m=>[m[1],{}]));
const el=id=>nodes.get(id);
const cases=[...html.split('</select>')[0].matchAll(/<option value="(\w+)"/g)].map(m=>m[1]);
const choose=el('scenario'), clock=el('clock');
choose.value=cases[0];
const scripts=[...html.matchAll(/<script src="([^"]+)"/g)].map(m=>read(m[1]));
assert.equal(scripts.length,2);
const data=vm.runInNewContext(scripts.join('\n')+'\npeerWindowData',{document:{getElementById:el}});
assert.deepEqual(Object.keys(data),cases);
const chart=()=>el('chart').innerHTML, file='examples/peer_window.svg';
assert.match(chart(),/21 clocks later/);
assert.match(el('detail').textContent,/T1 waits until 160/);
assert.match(el('rows').innerHTML,/P10/);
if(process.argv.includes('--write'))fs.writeFileSync(file,chart()+'\n');
assert.equal(read(file),chart()+'\n');
el('swap').onclick();
assert.match(chart(),/304 clocks earlier/);
assert.equal(clock.value,234);
el('swap').onclick();
assert.equal(clock.value,150);
let total=0;
for(const name of cases) for(const ring of ['1','2']){
  el('ring').value=ring;
  el('ring').onchange();
  choose.value=name;
  choose.onchange();
  const focus=clock.value;
  const {periods,counts}=data[name];
  const runs=ring==='1'?data[name].runs:data[name].control;
  if(name==='contest' && ring==='2') assert.match(chart(),/9 clocks earlier/);
  assert.equal(counts.reduce((a,b)=>a+b),periods.reduce((a,b)=>a*b));
  assert.equal(clock.max,Math.max(...runs.map(r=>r.joint))-1);
  for(let t=0;t<=clock.max;t++){
    clock.value=String(t);
    clock.oninput();
    const rows=el('rows').innerHTML;
    assert.doesNotMatch(rows+chart()+el('detail').textContent,/NaN|undefined|Infinity/);
    const table=rows.split('<tr>').slice(1);
    assert.equal(table.length,4);
    runs.forEach((r,i)=>{
      if(t>=r.joint) return assert.match(table[i],/Finished/);
      const live=r.rows.filter(x=>x[0]<=t).length-r.rows.filter(x=>x[2]<=t).length;
      assert.ok(table[i].includes('<td>'+live+' / '+r.depth+'</td>'));
      const fire=r.rows.findIndex(x=>x[2]===t);
      if(r.holds.some(([start,end])=>start<=t && t<end)) assert.match(table[i],/>Held</);
      if(fire>=0) assert.ok(table[i].includes('P'+fire+' accepted'));
    });
    total++;
  }
  assert.ok(el('next').disabled);
  while(+clock.value>0){
    const t=+clock.value;
    el('prev').onclick();
    assert.ok(+clock.value<t);
  }
  assert.ok(el('prev').disabled);
  el('next').onclick();
  assert.ok(clock.value>0);
  el('focusEdge').onclick();
  assert.equal(clock.value,focus);
}
console.log('Checked',total,'edge selections, reservation counts, transfers, navigation and SVG');
