'use strict';
const assert=require('node:assert/strict');
const fs=require('node:fs');
const vm=require('node:vm');
const read=name=>fs.readFileSync(__dirname+'/../'+name,'utf8');
const page=read('filter.html');
const csv=read('examples/filter_classes.csv').trimEnd().split('\n').slice(1);
const ui={};
for(const [,id] of page.matchAll(/ id="(\w+)"/g)) ui[id]={style:{},setAttribute(k,v){this[k]=v;}};
ui.records.textContent=page.match(/id="records"[^>]*>(.+?)<\/script>/)[1];
const data=JSON.parse(ui.records.textContent);
const ctx={document:{getElementById:id=>ui[id]}};
vm.runInNewContext(page.match(/<script>([\s\S]*?)<\/script>/)[1],ctx);
assert.equal(ui.base.textContent,'46');
assert.equal(ui.early.textContent,'46 (0)');
assert.equal(ui.full.textContent,'44 (-2)');
ui.last.onclick();
assert.match(ui.cursor.textContent,/3 compatible/);
ui.end.onclick();
assert.match(ui.cursor.textContent,/1 compatible/);
ui.switch.onclick();
assert.equal(ui.full.textContent,'59 (+17)');
assert.equal(ui.message.className,'warn');
ui.reset.onclick();
assert.equal(ui.full.textContent,'42 (0)');
ui.ambiguous.onclick();
assert.equal(ui.rule2.textContent,'Issue immediately');
for(const id of ['training','target']){
 const before=ui[id].innerHTML;
 const event={target:{closest:()=>({dataset:{i:'2'}})}};
 ui[id].onclick(event);
 assert.notEqual(ui[id].innerHTML,before);
 ui[id].onclick(event);
 assert.equal(ui[id].innerHTML,before);
}

assert.equal(csv.length,203);
assert.deepEqual(data.examples,csv.map(line=>{
 const [a,b,,mask]=line.split(',');
 return [a,b,mask];
}));
for(const [a,b,mask] of data.examples){
 for(const p of b.split('|')){
  const {train,states}=ctx.inspect(p,mask);
  assert.equal(states[train.last-7].join('|'),a);
  assert.equal(states.at(-1).join('|'),b);
 }
}
const scores={};
for(const p of data.phases){
 for(let n=0;n<256;n++){
  const w=n.toString(2).padStart(8,'0'),target=[...w].reverse().join('');
  const {train,states}=ctx.inspect(p,w);
  const delta=ctx.simulate(p,target,true).cycles-ctx.simulate(p,target,false).cycles;
  for(const [tap,set] of [['last',states[train.last-7]],['full',states.at(-1)]]){
   assert.ok(set.includes(p));
   const key=tap+','+(ctx.permitted(set)?delta:0);
   scores[key]=(scores[key]||0)+1;
  }
 }
}
const table=read('examples/filter_direct.csv').trimEnd().split('\n').slice(1);
assert.deepEqual(scores,Object.fromEntries(table.map(row=>{
 const [tap,d,n]=row.split(',');
 return [tap+','+d,Number(n)];
})));
console.log('Filter viewer passed 203 class transitions and 6912 paired replays');
