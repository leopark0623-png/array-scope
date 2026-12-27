'use strict';
const fs = require('node:fs'), vm = require('node:vm'), assert = require('node:assert/strict');
const read=f=>fs.readFileSync(f,'utf8');
const html=read('trace-reader.html');
const nodes=new Map([...html.matchAll(/ id="sd(\w+)"/g)].map(m=>[m[1],{}]));
const get=id=>nodes.get(id);
const [lo,hi,value]=html.match(/id="sdArrival" min="(\d+)" max="(\d+)" value="(\d+)"/).slice(1);
get('Arrival').value=value;
const scripts=[...html.matchAll(/<script src="(examples\/deadline_shared[^"]+)"/g)].map(m=>read(m[1]));
assert.equal(scripts.length,2);
const {rows,starts}=vm.runInNewContext(scripts.join('\n')+'\nsharedDeadlineData',
  {document:{getElementById:id=>get(id.slice(2))}});
const svg=()=>get('Plot').innerHTML;
const file='examples/shared_deadline.svg';
if(process.argv.includes('--write')) fs.writeFileSync(file,svg()+'\n');
assert.equal(svg()+'\n',read(file));
assert.match(get('Command').textContent,/--replay 30 3 24 40/);
assert.deepEqual([+lo,+hi,rows.length],[0,54,55]);
for(let t=+lo;t<=+hi;t++) {
  get('Arrival').value=String(t);
  get('Arrival').oninput();
  const first=rows.findIndex((r,i)=>i>=t && r.joint<=147);
  assert.equal(starts[t],first);
  assert.equal(get('Edge').textContent,String(t));
  const table=[], commands=[];
  for(const s of [t,first]) {
    const r=rows[s];
    table.push(String(s),String(r.joint),r.late+' / '+r.runs,String(r.peer-t));
    for(const args of [[r.phase,...r.edges],[r.peerPhase,...r.peerEdges]])
      commands.push('python3 -B examples/shared_deadline.py --replay '+s+' '+args.join(' '));
  }
  assert.deepEqual([...get('Rows').innerHTML.matchAll(/<td>(.*?)<\/td>/g)].map(m=>m[1]),table);
  assert.deepEqual(get('Command').textContent.split('\n').filter(s=>!s.startsWith('#')),commands);
  assert.ok(svg().includes('Selected edge '+t+'.'));
  assert.equal(svg().match(/<path /g).length,110);
}
get('Wait').onclick();
assert.equal(get('Edge').textContent,'0');
assert.match(get('Result').textContent,/10 clocks until edge 10/);
get('Peak').onclick();
assert.equal(get('Edge').textContent,'36');
assert.match(get('Result').textContent,/150 to 146/);
console.log('Verified all 55 arrivals, 220 replay commands and both shortcuts');
