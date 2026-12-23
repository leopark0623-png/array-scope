'use strict';
const assert=require('node:assert/strict');
const fs=require('node:fs');
const vm=require('node:vm');
const read=name=>fs.readFileSync(__dirname+'/../'+name,'utf8');
const page=read('live.html');
const csv=read('examples/live_width.csv').trimEnd().split('\n').slice(1);
const ui={};
for(const [,id] of page.matchAll(/ id="(\w+)"/g)) ui[id]={style:{},setAttribute(k,v){this[k]=v;}};
ui.records.textContent=page.match(/id="records"[^>]*>(.+?)<\/script>/)[1];
const data=JSON.parse(ui.records.textContent);
const ctx={document:{getElementById:id=>ui[id]}};
vm.runInNewContext(page.match(/<script>([\s\S]*?)<\/script>/)[1],ctx);
assert.equal(data.length,16);
assert.deepEqual(data.map(row=>row.join(',')),csv);
const pack='03312';
for(let n=0;n<32;n++){
 const bits=n.toString(2).padStart(5,'0');
 ctx.show(bits);
 const key=bits[0]==='0'?bits:[...bits].map(x=>1-Number(x)).join('');
 const [,shared,p,w,a,x,q,v,b,y]=data.find(row=>row[0]===key);
 assert.notEqual(x,y);
 assert.equal([...a].map(i=>bits[i]).join(''),[...b].map(i=>bits[i]).join(''));
 const first=[...a].findIndex((c,i)=>pack[c]!==pack[b[i]]);
 assert.ok(first>=0);
 assert.ok(ui.verdict.textContent.includes('clock '+(first+7)+' '));
 assert.equal((ui.signals.innerHTML.match(/<span /g)||[]).length,shared.length*7);
 for(const [id,phase,word,pause] of [['A',p,w,x],['B',q,v,y]]){
  const body=ui['job'+id].innerHTML;
  assert.ok(body.includes(phase)&&body.includes(word));
  assert.equal(body.includes('Pause one clock'),Boolean(pause));
 }
 const toggle=()=>ui.pins.onclick({target:{closest:()=>({dataset:{i:String(n%5)}})}});
 const old=ui.pins.innerHTML;
 toggle();assert.notEqual(old,ui.pins.innerHTML);
 toggle();assert.equal(old,ui.pins.innerHTML);
 ui.invert.onclick();assert.notEqual(old,ui.pins.innerHTML);
}
for(const id of ['valid','slot','take'])ui[id].onclick();
console.log('Validated 32 binary encoders against the counterexample table');
