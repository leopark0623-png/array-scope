'use strict';
const fs=require('node:fs'),vm=require('node:vm'),assert=require('node:assert/strict');
const read=p=>fs.readFileSync(p,'utf8');
const html=read('peer-audit.html');
const dom=new Map([...html.matchAll(/ id="(\w+)"/g)].map(m=>[m[1],{style:{}}]));
const el=id=>dom.get(id);
const cases=[...html.matchAll(/<option value="(\w+)"/g)].map(m=>m[1]);
const select=el('scenario'), clock=el('clock'), file=el('file');
select.value=cases[0];
const scripts=[...html.matchAll(/<script src="([^"]+)"/g)].map(m=>read(m[1]));
assert.equal(scripts.length,3);
let download,blob,revoked;
const context={
  document:{getElementById:el,createElement:()=>({click(){download=this.download;}})},
  TextDecoder,Blob,setTimeout:fn=>fn(),
  URL:{createObjectURL:b=>{blob=b;return 'test';},revokeObjectURL:u=>{revoked=u;}}
};
const data=vm.runInNewContext(scripts.join('\n')+'\npeerAuditData',context);
assert.deepEqual(cases.slice().sort(),Object.keys(data).sort());
const chart=()=>el('chart').innerHTML, svg='examples/peer_audit.svg';
assert.equal(+clock.value,3);
assert.match(el('diff').textContent,/return_id expected P1, observed P0/);
if(process.argv.includes('--write')) fs.writeFileSync(svg,chart()+'\n');
assert.equal(read(svg),chart()+'\n');
function choose(name) { select.value=name;select.onchange(); }
let total=0;
for(const name of cases) {
  choose(name);
  const planned=data[name].startsWith('AS2,');
  const fault=name==='probed' || name.endsWith('Fault') || ['missingRetry','extraRetry'].includes(name);
  if(name==='silent') assert.equal(+clock.value,27);
  if(name==='probed') {
    assert.match(el('diff').textContent,/reset expected 1, observed 0/);
    assert.match(chart(),/Recorded reset/);
  }
  const refill=name.startsWith('refill');
  if(name==='refillFault') {
    const image='examples/refill.svg';
    if(process.argv.includes('--write')) fs.writeFileSync(image,chart()+'\n');
    assert.equal(read(image),chart()+'\n');
    assert.match(el('diff').textContent,/output_word expected 2768241150, observed 2768240895/);
    assert.match(chart(),/A50001FE/);
    assert.match(chart(),/A50000FF/);
  }
  const edge=refill?(fault?15:127):name==='silent'?95:name==='probed'?27:planned?(fault?7:103):name.startsWith('tiny')?(fault?3:95):(fault?53:410);
  if(name==='missingRetry'){
    assert.match(el('diff').textContent,/issue expected T0, observed –/);
    const plot='examples/issue_plan.svg';
    if(process.argv.includes('--write')) fs.writeFileSync(plot,chart()+'\n');
    assert.equal(read(plot),chart()+'\n');
  }
  assert.equal(+clock.max,edge);
  assert.equal(el('trim').disabled,!fault);
  assert.equal(el('result').hidden,false);
  for(let t=0;t<=edge;t++){
    clock.value=String(t);
    clock.oninput();
    const rows=el('rows').innerHTML;
    assert.doesNotMatch(chart()+rows,/undefined|NaN|Infinity/);
    assert.equal(rows.match(/<tr/g).length,refill?22:name==='probed'?19:planned?18:16);
    assert.equal(rows.includes('Mismatch'),fault && t===edge);
    assert.equal(el('prev').disabled,t===0);
    assert.equal(el('next').disabled,t===edge);
    total++;
  }
  el('prev').onclick();
  assert.equal(+clock.value,edge-1);
  el('next').onclick();
  assert.equal(+clock.value,edge);
  el('prev').onclick();
  el('end').onclick();
  assert.equal(+clock.value,edge);
}
function open(text){
  file.files=[new Blob([text])];
  return file.onchange();
}
async function files(){
  // Opening the project index link selects the failing capture directly.
  const deep={...context,location:{hash:'#refillFault'}};
  select.value=cases[0];
  vm.runInNewContext(scripts.join('\n'),deep);
  assert.equal(select.value,'refillFault');
  assert.equal(chart()+'\n',read('examples/refill.svg'));
  choose('refillFault');
  el('trim').onclick();
  const handoff=await blob.text();
  assert.match(handoff,/^AS2,prefix,16,/);
  await open(handoff);
  assert.equal(chart()+'\n',read('examples/refill.svg'));
  await open(data.refill.replace(',full,128,',',full,127,').trim().split('\n').slice(0,-1).join('\n'));
  assert.match(el('summary').textContent,/Unfinished full capture/);
  assert.ok(el('result').hidden);
  choose('extraRetry');
  el('trim').onclick();
  const retry=await blob.text();
  assert.match(retry,/^AS2,prefix,8,/);
  await open(retry);
  assert.match(el('diff').textContent,/issue expected –, observed T0/);
  assert.match(el('params').textContent,/resets none/);
  choose('tinyFault');
  el('save').onclick();
  assert.equal(download,'capture.csv');
  assert.equal(await blob.text(),data.tinyFault);
  el('trim').onclick();
  assert.equal(download,'prefix.csv');
  assert.equal(revoked,'test');
  const prefix=await blob.text();
  assert.equal(prefix.trim().split('\n').length,6);
  await open(prefix);
  assert.equal(chart()+'\n',read(svg));
  await open(prefix.replace('prefix,4','prefix,3').trim().split('\n').slice(0,-1).join('\n'));
  assert.match(el('summary').textContent,/incomplete/);
  assert.ok(el('trim').disabled);
  for(const bad of ['<svg>','\uFEFF'+data.tiny,'a'.repeat(1048577)]) {
    await open(bad);
    assert.ok(el('result').hidden && el('trim').disabled && el('save').disabled);
  }
  let finish;
  file.files=[{size:10,arrayBuffer:()=>new Promise(resolve=>{finish=resolve;})}];
  const loading=file.onchange();
  choose('tiny');
  finish(new ArrayBuffer(0));
  await loading;
  assert.match(el('summary').textContent,/signals match/);
  console.log(total+' displayed edges, downloads, local imports and stale read checked');
}
files().catch(e=>{console.error(e);process.exitCode=1;});
