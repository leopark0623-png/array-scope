'use strict';
const fs=require('node:fs'),vm=require('node:vm'),assert=require('node:assert/strict');
const read=p=>fs.readFileSync(p,'utf8');
const html=read('sink-probes.html');
const dom=new Map([...html.matchAll(/ id="(\w+)"/g)].map(m=>[m[1],{}]));
const el=id=>dom.get(id);
el('group').value='base';
el('fault').value='mux';
el('clock').value='13';
const scripts=[...html.matchAll(/<script src="([^"]+)"/g)].map(m=>read(m[1]));
assert.equal(scripts.length,2);
const data=vm.runInNewContext(scripts.join('\n')+'\nsinkProbes',{document:{getElementById:el}});
const svg='examples/sink_probes.svg';
if(process.argv.includes('--write')) fs.writeFileSync(svg,el('plot').innerHTML+'\n');
assert.equal(read(svg),el('plot').innerHTML+'\n');
assert.match(el('result').textContent,/4 wires · 126 of 130/);
assert.match(el('rows').innerHTML,/0x84 · held.*0x21 · held/);
assert.match(el('story').textContent,/difference at 13.*times match/);
el('miss').onclick();
assert.equal(el('group').value,'bit');
assert.equal(el('clock').value,'0');
assert.match(el('story').textContent,/misses/);
el('eight').onclick();
assert.ok(el('miss').disabled);
assert.match(el('result').textContent,/130 of 130/);
el('none').onclick();
assert.match(el('result').textContent,/0 of 130/);
for(let i=0;i<13;i++){
  const box=el('w'+i);
  box.checked=true;
  box.onchange();
  assert.match(el('result').textContent,new RegExp('^'+(i+1)+' wires'));
}
el('four').onclick();
let total=0;
for(const [group,runs] of Object.entries({...data.runs,bit:{mux:data.extra}})){
  el('group').value=group;
  el('group').onchange();
  for(const [fault,rows] of Object.entries(runs)){
    el('fault').value=fault;
    el('fault').onchange();
    assert.equal(el('fault').disabled,group==='bit');
    assert.equal(+el('clock').max,rows.length-1);
    for(const [i,r] of rows.entries()){
      el('clock').value=String(i);
      el('clock').oninput();
      assert.equal(el('story').textContent.includes('Selection detects'),!!(r.mask&166));
      assert.equal(el('story').textContent.includes('Port mismatch'),r.port!==null);
      assert.equal(el('rows').innerHTML.includes('class="bad"'),!!r.mask);
      assert.equal(el('command').textContent,'python3 examples/sink_probes.py --case '+group+' '+fault+' '+i);
      assert.doesNotMatch(el('rows').innerHTML+el('position').textContent,/NaN|undefined/);
      total++;
    }
  }
}
el('stall').onclick();
assert.equal(el('clock').value,'13');
assert.equal(el('group').value,'base');
console.log(total+' paired cases, 13 switches, presets, missed-case navigation and plot verified');
