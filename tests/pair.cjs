'use strict';
const assert=require('node:assert/strict'),fs=require('node:fs'),vm=require('node:vm');
const html=fs.readFileSync(__dirname+'/../pair.html','utf8');
const ui={};
for(const [,id] of html.matchAll(/ id="(\w+)"/g))ui[id]={children:[]};
ui.data.textContent=html.match(/id="data">(.+?)<\/script>/)[1];
const ctx={document:{getElementById:id=>ui[id]}};
vm.runInNewContext(html.match(/<script>([\s\S]*?)<\/script>/)[1],ctx);
const entries=Object.entries(JSON.parse(ui.data.textContent));
assert.equal(entries.length,441);
let cells=0;
for(const [key,[legal,turns,t]] of entries){
  const [z,k,x]=key.split('-').map(Number);
  ctx.show(z,k,x);
  assert.equal(ui.command.textContent,'2 2 00001 5 '+z+' pool double '+k+' 1 '+x+' 1');
  const map=Array.from(ui.map.innerHTML.matchAll(/data-a="(\d+)" data-b="(\d+)" class="(\w+)"[^>]*>(.)</g));
  assert.equal(map.length,84);
  for(const [,a,b,c,v] of map){
    const ok=legal.some(([i,j])=>i===+a&&j===+b);
    assert.equal(c,ok?(+a<+b?'a':'b'):'no');
    assert.equal(v==='*',t!==null&&turns.A[0]===+a&&turns.B[0]===+b);
    ui.map.onclick({target:{dataset:{a,b}}});
    assert.equal(ui.explain.textContent.includes('fits'),ok);
    cells++;
  }
  assert.equal(ui.result.textContent==='No legal order',!legal.length);
  if(t!==null)assert.ok(ui.record.innerHTML.includes('in '+t+' clocks'));
}
for(const [i,expected] of ['A must go first','Either order works','No legal order','Either order works'].entries()){
  ui.presets.onclick({target:{dataset:{i}}});
  assert.equal(ui.result.textContent,expected);
}
ui.k.value=6;
ui.k.oninput();
assert.equal(ui.x.value,6);
console.log('Checked '+cells+' map cells across '+entries.length+' runs');
