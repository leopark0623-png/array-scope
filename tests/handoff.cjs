'use strict';
const fs=require('node:fs'),vm=require('node:vm'),assert=require('node:assert/strict');
const read=p=>fs.readFileSync(p,'utf8');
const html=read('return-lane.html');
const nodes=new Map([...html.matchAll(/ id="(handoff\w+)"/g)].map(m=>[m[1],{}]));
const get=id=>nodes.get('handoff'+id);
const scripts=[...html.matchAll(/<script src="(examples\/handoff[^"]*)"/g)].map(m=>read(m[1]));
assert.equal(scripts.length,2);
const [,lo,hi,start]=html.match(/id="handoffTime" type="range" min="(\d+)" max="(\d+)" value="(\d+)"/);
get('Time').value=start;
const rows=vm.runInNewContext(scripts.join('\n')+'\nhandoffs',{document:{getElementById:id=>nodes.get(id)}});
const plot=()=>get('Plot').innerHTML;
const file='examples/handoff.svg';
if(process.argv.includes('--write')) fs.writeFileSync(file,plot()+'\n');
assert.equal(read(file),plot()+'\n');
assert.equal(rows.length,95);
let changes=0;
for(let t=+lo;t<=+hi;t++){
  get('Time').value=String(t);get('Time').oninput();
  const [clock,a,b]=rows[t-lo];
  assert.equal(clock,t);
  assert.equal(a[0],t<=151?2:1);
  assert.equal(b[0],t<=159?2:1);
  assert.equal(get('At').textContent,String(t));
  assert.equal(plot().includes('Different jobs'),a[0]!==b[0]);
  assert.equal((plot().match(/<rect /g)||[]).length,192);
  assert.ok(plot().includes('>'+a[1]+'<')&&plot().includes('>'+b[1]+'<'));
  if(a[0]!==b[0]){
    changes++;
    assert.match(get('Text').textContent,/mix different results/);
  }else assert.match(get('Text').textContent,/Both publish/);
}
assert.equal(changes,8);
for(const [id,t] of [['Tie',151],['Split',152],['End',160]]){
  get(id).onclick();
  assert.equal(get('At').textContent,String(t));
}
console.log('95 positions, 8 mismatched job IDs, 3 buttons and SVG verified.');
