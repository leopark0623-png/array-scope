'use strict';
const assert=require('node:assert/strict');
const fs=require('node:fs');
const vm=require('node:vm');
const read=file=>fs.readFileSync(__dirname+'/../'+file,'utf8');
const page=read('predict.html');
const rows=read('examples/predict.csv').trim().split('\n').slice(1);
const ui={};
for(const [,key] of page.matchAll(/ id="(\w+)"/g)) ui[key]={};
ui.records.textContent=page.match(/id="records">(.+?)<\/script>/)[1];
const data=JSON.parse(ui.records.textContent);
const ids=Array.from(page.matchAll(/option value="(\d+)"/g),m=>m[1]);
assert.deepEqual(ids.slice().sort(),Object.keys(data).sort());
vm.runInNewContext(page.match(/<script>([\s\S]*?)<\/script>/)[1],
                   {document:{getElementById:id=>ui[id]}});
assert.equal(ui.pick.value,'492');
const labels={defer:'Wait one clock',probe:'Probe now',forced:'Issue after waiting',issue:'Issue'};
let positions=0;
for(const id of ids){
  const [r,tracks,logs]=data[id];
  assert.equal(r.join(','),rows[+id]);
  ui.pick.value=id;
  ui.pick.onchange();
  assert.deepEqual(Array.from(ui.bars.innerHTML.matchAll(/<b>(\d+)<\/b>/g),m=>+m[1]),r.slice(9,13));
  assert.ok(ui.note.textContent.length>30);
  const start=+ui.clock.min,end=+ui.clock.max;
  assert.equal(start,r[5]+r[1]/2+1);
  assert.equal(end,Math.max(...r.slice(9,13))-1);
  const jumps=[];
  for(let t=start;t<=end;t++){
    ui.clock.value=String(t);
    ui.clock.oninput();
    assert.equal(ui.stamp.textContent,'Clock '+t);
    const panels=ui.cards.innerHTML.split('<article>').slice(1);
    assert.equal(panels.length,2);
    for(const [j,panel] of panels.entries()){
      const term=tracks[j+1];
      const entry=logs[j].find(e=>e[0]===t);
      const q=term.findIndex(e=>e[0]===t),k=term.findIndex(e=>e[1]===t);
      const action=entry?labels[entry[3]]:t>=r[j+10]?'Finished':'No eligible read';
      assert.equal(panel.match(/class="action">([^<]+)/)[1],action+(q<0?'':' · term '+(q+1)));
      assert.equal(panel.match(/<p>(.*?)<\/p>/)[1],k<0?'No transfer':
                   'Term '+(k+1)+' transferred after '+(t-term[k][0])+(t-term[k][0]===1?' clock':' clocks'));
      if(entry && ['probe','defer'].includes(entry[3]) && !jumps.includes(t)) jumps.push(t);
      if(entry) assert.ok(panel.includes('This parity '+(entry[1]||'unknown')+' · Other '+(entry[2]||'unknown')));
    }
    positions++;
  }
  ui.next.onclick();
  assert.equal(+ui.clock.value,end);
  ui.prev.onclick();
  assert.equal(+ui.clock.value,end-1);
  ui.next.onclick();
  for(const t of jumps){ui.jump.onclick();assert.equal(+ui.clock.value,t);}
}
console.log('Prediction viewer verified',ids.length,'cases and',positions,'clock positions');
