'use strict';
const assert=require('node:assert/strict');
const fs=require('node:fs');
const vm=require('node:vm');
const read=name=>fs.readFileSync(__dirname+'/../'+name,'utf8');
const page=read('range.html');
const csv=read('examples/range.csv').trimEnd().split('\n').slice(1);
const ui={};
for(const [,id] of page.matchAll(/ id="(\w+)"/g)) ui[id]={setAttribute(k,v){this[k]=v;}};
ui.records.textContent=page.match(/id="records"[^>]*>(.+?)<\/script>/)[1];
const [branches,data]=JSON.parse(ui.records.textContent);
vm.runInNewContext(page.match(/<script>([\s\S]*?)<\/script>/)[1],
                   {document:{getElementById:id=>ui[id]}});
assert.deepEqual(branches.map(pair=>pair.map(v=>v[0])),[[89,87],[85,87]]);
assert.equal(ui.pick.value,'444');
assert.match(ui.edge.textContent,/Clock 23 /);
for(const [button,i] of [['now',0],['wait',1]]){
  ui[button].onclick();
  assert.equal(ui[button]['aria-pressed'],'true');
  const cells=Array.from(ui.result.innerHTML.matchAll(/<td[^>]*>(.*?)<\/td>/g),m=>m[1]);
  assert.deepEqual(cells,['89','87',i?'+0':'+2','85','87',i?'+2':'+0']);
}
let checked=0;
const ids=Array.from(page.matchAll(/option value="(\d+)"/g),m=>m[1]);
assert.deepEqual(ids.sort(),Object.keys(data).sort());
for(const id of ids){
  ui.pick.value=id;ui.pick.onchange();
  const [row,reads,events]=data[id];
  assert.equal(row.join(','),csv[id]);
  const samples=reads.slice().sort((a,b)=>a[2]-b[2]);
  const latest=[null,null];
  ui.slide.value='0';ui.slide.oninput();
  for(const [index,[t,low,high,action]] of events.entries()){
    assert.equal(Number(ui.slide.value),index);
    assert.equal(ui.edge.textContent,'Clock '+t+' · '+(index+1)+' of '+events.length);
    while(samples.length && samples[0][2]<=t){
      const r=samples.shift();latest[r[0]%2]=r;
    }
    const cells=Array.from(ui.tracks.innerHTML.matchAll(/<span class="([^"]*)">/g),m=>m[1]);
    assert.equal(cells.length,14);
    for(let j=0;j<14;j++){
      const r=latest[(t+Math.floor(j/7))%2],age=j%7+1;
      assert.equal(cells[j].includes('possible'),!!r && age>=Math.min(7,r[3]) && age<=Math.min(7,r[4]));
      assert.equal(cells[j].includes('actual'),!!r && age===Math.min(7,r[5]));
    }
    assert.equal(low,Math.min(7,(latest[t%2]||[])[3]||0));
    assert.equal(high,Math.min(7,(latest[1-t%2]||[])[4]||0));
    assert.equal(ui.explain.textContent.startsWith('Wait'),action==='defer');
    assert.equal(ui.explain.textContent.includes('guarantees'),action==='forced');
    checked++;ui.next.onclick();
  }
  assert.ok(ui.next.disabled);
  ui.prev.onclick();
  assert.equal(Number(ui.slide.value),events.length-2);
}
console.log('Verified both choices and '+checked+' scheduling decisions');
