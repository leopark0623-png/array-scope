'use strict';
const assert=require('node:assert/strict');
const fs=require('node:fs');
const vm=require('node:vm');
const read=name=>fs.readFileSync(__dirname+'/../'+name,'utf8');
const page=read('issue_window.html');
const csv=read('examples/issue_window.csv').trimEnd().split('\n').slice(1);
const ui={};
for(const [,id] of page.matchAll(/ id="(\w+)"/g)) ui[id]={setAttribute(k,v){this[k]=v;}};
ui.records.textContent=page.match(/id="records"[^>]*>(.+?)<\/script>/)[1];
const data=JSON.parse(ui.records.textContent);
vm.runInNewContext(page.match(/<script>([\s\S]*?)<\/script>/)[1],
                   {document:{getElementById:id=>ui[id]}});
let requests=0,steps=0;
const click=(id,i)=>ui[id].onclick({target:{closest:()=>({dataset:{id:i}})}});
assert.equal(csv.length,864);
assert.equal(Object.keys(data).length,5);
for(const [f,samples] of Object.entries(data)){
 assert.equal(samples.length,8);
 for(const [i,d] of samples.entries()){
  assert.ok(csv.includes(Object.values(d.summary).join(',')));
  ui.family.value=f;ui.world.value=i%4;ui.phase.value=i>>2;ui.phase.onchange();
  assert.equal(d.summary.cold_word,samples[0].summary.cold_word);
  assert.equal(ui.word.textContent,'0x'+d.summary.cold_word);
  const cycles=d.events.map(x=>x.at(-1)[3]+3);
  assert.deepEqual([...ui.scores.innerHTML.matchAll(/<b>(\d+)/g)].map(m=>+m[1]),cycles);
  assert.equal(cycles[0],d.summary.immediate);
  assert.equal(cycles[2],d.summary.cold_cycles);
  for(const [j,[row,s,r,ok,e]] of d.log.slice(0,6).entries()){
   click('steps',j);
   assert.ok(ui.pins.textContent.startsWith('t '+(d.begin+j)+' ·'));
   assert.equal(r,+d.ready[(d.begin+j)%64]);
   if(row>=0&&ok){
    const bit=row*6+(s+1)*2+r;
    assert.ok(ui.note.textContent.includes('bit '+bit+' is '));
    assert.equal(e,parseInt(d.summary.cold_word,16)>>bit&1?'W':'I');
   }
   steps++;
  }
  for(let k=0;k<d.events[0].length;k++){
   click('request',k);
   const cells=[...ui.numbers.innerHTML.matchAll(/<td>(\d+)<\/td>/g)].map(m=>+m[1]);
   assert.deepEqual(cells,d.events.flatMap(x=>x[k]));
   assert.ok(!/NaN|undefined/.test(ui.bars.innerHTML));
   requests++;
  }
 }
}
ui.reset.onclick();
assert.match(ui.effect.textContent,/9 cycles slower/);
assert.match(ui.note.textContent,/bit 9 is set/);
console.log('Verified',steps,'controller steps and',requests,'request comparisons.');
