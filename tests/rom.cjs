'use strict';
const assert=require('node:assert/strict');
const fs=require('node:fs');
const vm=require('node:vm');
const read=name=>fs.readFileSync(__dirname+'/../'+name,'utf8');
const page=read('rom.html');
const csv=read('examples/preview.csv').trimEnd().split('\n').slice(1);
const ui={};
for(const [,id] of page.matchAll(/ id="(\w+)"/g)) ui[id]={setAttribute(k,v){this[k]=v;}};
ui.records.textContent=page.match(/id="records"[^>]*>(.+?)<\/script>/)[1];
const data=JSON.parse(ui.records.textContent);
vm.runInNewContext(page.match(/<script>([\s\S]*?)<\/script>/)[1],
                   {document:{getElementById:id=>ui[id]}});
const sizes=read('examples/policy_rom.csv').trimEnd().split('\n').slice(1);
assert.equal(data.length,1080);
const names=['Tree','Merged','Pruned DAG','Pruned tree'];
let count=0;
for(let id=0;id<120;id++){
  ui.pick.value=String(id);
  ui.pick.onchange();
  const options=[];
  for(let i=0;i<9;i++){
    const index=id*9+i;
    const r=data[index];
    assert.equal(r.slice(0,18).join(','),sizes[index]);
    assert.equal(r[18],Number(csv[id].split(',')[10+i]));
    for(let j=0;j<4;j++){
      const [states,n,bytes]=r.slice(2+j*3,5+j*3);
      const bits=Math.ceil(Math.log2(states));
      const width=bits*(j===0||j===3?1:2)+r[1]+5;
      assert.equal(bytes,4+Math.ceil(n*width/8));
      options.push([r[18],r[1],bytes,j]);
    }
    ui.lead.value=String(i);
    ui.lead.oninput();
    assert.equal(ui.gap.textContent,'Worst gap +'+r[18]+' clocks');
    assert.equal(ui.flip.textContent,'Memory A, RX 1. Flip clock '+r[14]+'. First miss at clock '+r[15]+'.');
    assert.equal(ui.compare.textContent,'With fallback '+r[16]+' clocks · Immediate issue '+r[17]+' clocks');
    for(const j of [4,7,10,13])assert.ok(ui.plot.innerHTML.includes('<strong>'+r[j]+' B</strong>'));
  }
  for(const cap of new Set([0,...options.flatMap(o=>[o[2]-1,o[2]])])){
    ui.budget.value=String(cap);
    ui.budget.oninput();
    const fits=options.filter(o=>o[2]<=cap);
    let expected='No tested encoding fits this budget.';
    if(fits.length){
      const gap=Math.min(...fits.map(o=>o[0]));
      const k=Math.min(...fits.filter(o=>o[0]===gap).map(o=>o[1]));
      const choices=fits.filter(o=>o[0]===gap && o[1]===k);
      const size=Math.min(...choices.map(o=>o[2]));
      const name=names[choices.find(o=>o[2]===size)[3]];
      expected='Best fit · '+name+' · '+size+' B · '+(k===63?'full schedule':k+' ahead')+' · worst gap +'+gap+' clocks';
    }
    assert.equal(ui.choice.textContent,expected);
    count++;
  }
}
ui.limit.onclick();
assert.match(ui.choice.textContent,/29 B · 5 ahead · worst gap \+0/);
ui.budget.value='28';
ui.budget.oninput();
assert.match(ui.choice.textContent,/worst gap \+2/);
ui.cost.onclick();
assert.equal(ui.pick.value,'63');
ui.miss.onclick();
assert.equal(ui.compare.textContent,'With fallback 37 clocks · Immediate issue 29 clocks');
console.log('Verified 1080 ROM comparisons and '+count+' budget boundaries');
