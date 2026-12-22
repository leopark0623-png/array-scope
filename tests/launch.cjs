'use strict';
const fs = require('node:fs');
const vm = require('node:vm');
const assert = require('node:assert/strict');
const read = path => fs.readFileSync(__dirname+'/../'+path, 'utf8');
const page = read('launch.html');
const csv = read('examples/launch.csv').trimEnd().split('\n').slice(1);
const ui = {};
for (const [,id] of page.matchAll(/ id="(\w+)"/g)) {
  ui[id] = {setAttribute(k,v){this[k]=v;}};
}
ui.records.textContent = page.match(/id="records">(.+?)<\/script>/)[1];
const records = JSON.parse(ui.records.textContent);
assert.equal(records.length,433);
assert.deepEqual(records.slice(0,-1).map(([r])=>r.join(',')),csv);
vm.runInNewContext(page.match(/<script>([\s\S]*?)<\/script>/)[1],
                   {document:{getElementById:id=>ui[id]}});
assert.equal(ui.pick.value,'432');
assert.equal(ui.clock.value,'23');
ui.jump.onclick();
assert.equal(ui.clock.value,'25');
ui.prev.onclick();
assert.equal(ui.clock.value,'24');
ui.next.onclick();
assert.equal(ui.clock.value,'25');
for (const [id,index] of Object.entries({reset:242,gap:2,tie:324,long:432})) {
  ui[id].onclick();
  assert.equal(ui.pick.value,String(index));
  assert.equal(ui[id]['aria-pressed'],'true');
}
let clocks=0;
for (const [i,[r,a,b]] of records.entries()) {
  ui.pick.value=String(i);
  ui.pick.onchange();
  assert.equal(+ui.clock.min,r[2]+1+a.length/2);
  assert.equal(+ui.clock.max,r[8]-1);
  assert.equal(ui.jump.disabled,!r[11]);
  assert.ok(ui.summary.textContent.includes('Lower bound '+r[9]+' clocks'));
  for(let t=+ui.clock.min;t<=+ui.clock.max;t++) {
    ui.clock.value=String(t);
    ui.clock.oninput();
    assert.equal(ui.stamp.textContent,'Clock '+t);
    const panels=ui.panels.innerHTML.split('<article>').slice(1);
    assert.equal(panels.length,2);
    for (const [j,terms] of [a,b].entries()) {
      const notes=[];
      for(const [k,label] of ['Issue','Transfer','Collect'].entries()) {
        const q=terms.findIndex(row=>row[k]===t);
        if(q>=0) notes.push(label+' term '+(q+1)+' in slot '+terms[q][3]);
        if(j && k===0 && r[11].split(' ').includes(String(t))) notes.push('Defer an eligible read');
      }
      const finish=r[j?10:8];
      if(t>=finish) notes.push('Finished');
      if(t===finish-1) notes.push('Commit');
      if(t===finish-2) notes.push('Store');
      assert.equal(panels[j].match(/<p>(.*?)<\/p>/)[1],
                   notes.join(' · ')||'No transfer, collection or issue');
    }
    clocks++;
  }
}
console.log('Issue replay verified',records.length,'experiments and',clocks,'clock positions');
