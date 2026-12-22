'use strict';
const assert=require('node:assert/strict');
const fs=require('node:fs');
const vm=require('node:vm');
const read=name=>fs.readFileSync(__dirname+'/../'+name,'utf8');
const page=read('deployment.html');
const csv=read('examples/deployment_test.csv').trimEnd().split('\n').slice(1);
const ui={};
for(const [,id] of page.matchAll(/ id="(\w+)"/g)) ui[id]={setAttribute(k,v){this[k]=v;}};
ui.records.textContent=page.match(/id="records"[^>]*>(.+?)<\/script>/)[1];
const data=JSON.parse(ui.records.textContent);
vm.runInNewContext(page.match(/<script>([\s\S]*?)<\/script>/)[1],
                   {document:{getElementById:id=>ui[id]}});
assert.equal(csv.length,1920);
const list=csv.map(line=>line.split(','));
assert.deepEqual(data.rows,list.map(r=>r.slice(4).map(Number)));
assert.equal(data.panels.map(x=>x.join(',')).join('\n'),read('examples/deployment.csv').trimEnd().split('\n').slice(1).join('\n'));
const numbers=html=>[...html.matchAll(/<td>([0-9,]+)<\/td>/g)].map(m=>Number(m[1].replaceAll(',','')));
for(const [i,name] of ['all','early','late','rotate','tail'].entries()){
 ui.scenario.value=i-1;ui.scenario.onchange();
 const rows=list.filter(r=>i===0||r[1]===name);
 const expected=[];
 for(let k=4;k<8;k++){
  const costs=rows.map(r=>+r[k]),loss=rows.map(r=>r[k]-r[4]);
  expected.push(costs.reduce((x,y)=>x+y),loss.filter(x=>x>0).length,Math.max(0,...loss),loss.filter(x=>x>2).length);
 }
 assert.deepEqual(numbers(ui.scores.innerHTML),expected);
}
const click=(id,i)=>ui[id].onclick({target:{closest:()=>({dataset:{id:i}})}});
for(let i=0;i<16;i++){
 click('matrix',i);
 const c=data.cases[i];
 assert.equal(c.mask,i);
 assert.deepEqual(numbers(ui.trace.innerHTML),c.events.flatMap(events=>events.flatMap((r,j)=>[j+1,...r])));
 assert.deepEqual([...ui.factors.innerHTML.matchAll(/aria-pressed="(\w+)"/g)].map(m=>m[1]==='true'),[1,2,4,8].map(v=>!!(v&i)));
 if(ui.comment.textContent.includes('suffice')){
  assert.equal(c.cycles[1]-c.cycles[0],5);
  assert.deepEqual(c.events[1][0],[8,12,18,18]);
 }
 for(let k=0;k<4;k++){
  click('factors',k);
  assert.ok(ui.matrix.innerHTML.includes('aria-pressed="true"><span>'+(i^(1<<k))+'</span>'));
  click('factors',k);
 }
}
ui.base.onclick();assert.match(ui.readout.innerHTML,/>-4</);
ui.pair.onclick();assert.match(ui.readout.innerHTML,/>\+5</);
ui.all.onclick();assert.match(ui.readout.innerHTML,/>31</);
console.log('Verified 1,920 deployment rows, 5 summaries and 16 factor combinations.');
