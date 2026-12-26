'use strict';
const fs = require('node:fs'), vm = require('node:vm'), assert = require('node:assert/strict');
const read = name=>fs.readFileSync(name,'utf8');
const html = read('trace-reader.html');
const nodes = new Map([...html.matchAll(/ id="(slot\w+)"/g)].map(m=>[m[1],{}]));
const get = key=>nodes.get('slot'+key);
const cases = [...html.split('id="slotCase">')[1].split('</select>')[0].matchAll(/value="(\w+)"/g)].map(m=>m[1]);
get('Case').value=cases[0];
const scripts = [...html.matchAll(/<script src="(examples\/keep_slots[^"]*)"/g)].map(m=>read(m[1]));
assert.equal(scripts.length,2);
const data=vm.runInNewContext(scripts.join('\n')+'\nslotStudy',{document:{getElementById:id=>nodes.get(id)}});
assert.deepEqual(cases,Object.keys(data.cases));
const plot=()=>get('Chart').innerHTML, file='examples/keep_slots.svg';
assert.equal(get('Edge').textContent,'134 · reset');
assert.match(plot(),/54 clocks earlier/);
if (process.argv.includes('--write')) fs.writeFileSync(file,plot()+'\n');
assert.equal(read(file),plot()+'\n');
let count=0;
for (const name of cases) {
  const sample=data.cases[name];
  get('Case').value=name;
  get('Case').onchange();
  const slider=get('Time');
  assert.equal(+slider.value,sample.focus);
  assert.equal(+slider.max,Math.max(...sample.runs.map(r=>r.joint))-1);
  if(name==='loss') assert.match(plot(),/14 clocks later/);
  for(let t=0;t<=+slider.max;t++) {
    slider.value=String(t);
    slider.oninput();
    assert.doesNotMatch(plot(),/NaN|undefined|Infinity/);
    assert.equal(get('Edge').textContent.includes('reset'),sample.resets.includes(t));
    const cells=[...get('Rows').innerHTML.matchAll(/<td>([^<]*)<\/td>/g)].map(m=>m[1]);
    assert.equal(cells.length,12);
    for(const i of [0,1]) {
      const run=sample.runs[i];
      const e=[...run.events].reverse().find(a=>a.t<=t);
      const [read,reply,pending,stored,cancelled,n]=cells.slice(i*6,i*6+6);
      assert.equal(read,e.t===t&&e.issue>=0?String(e.issue):'—');
      assert.equal(reply,e.t===t&&e.reply>=0?e.reply+(e.stale?' stale':''):'—');
      assert.equal(pending,e.pending.join(', ')||'—');
      assert.equal(stored,e.stored.join(', ')||'—');
      assert.equal(cancelled,e.cancelled.join(', ')||'—');
      assert.equal(+n,e.accepted);
      if(t===+slider.max) assert.equal(+n,16);
    }
    if(name==='gap' && t===134) assert.deepEqual([cells[3],cells[9]],['—','3']);
    if(name==='loss' && t===216) assert.deepEqual([cells[0],cells[6],cells[10]],['1','—','0, 1, 2']);
    count++;
  }
  for(const key of ['Back','Next']) {
    while(!get(key).disabled) {
      const t=+slider.value;
      get(key).onclick();
      assert.ok(key==='Back'?+slider.value<t:+slider.value>t);
    }
    assert.equal(+slider.value,key==='Back'?0:+slider.max);
  }
}
console.log('Checked',count,'clock selections, both policies, event navigation and SVG');
