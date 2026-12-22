'use strict';
const assert=require('node:assert/strict');
const fs=require('node:fs');
const vm=require('node:vm');
const read=name=>fs.readFileSync(__dirname+'/../'+name,'utf8');
const page=read('port.html');
const csv=read('examples/port.csv').trimEnd().split('\n').slice(1);
const ui={};
for(const [,id] of page.matchAll(/ id="(\w+)"/g)) ui[id]={setAttribute(k,v){this[k]=v;}};
ui.records.textContent=page.match(/id="records"[^>]*>(.+?)<\/script>/)[1];
const data=JSON.parse(ui.records.textContent);
vm.runInNewContext(page.match(/<script>([\s\S]*?)<\/script>/)[1],
                   {document:{getElementById:id=>ui[id]}});
let clocks=0;
for(const [s,[r,traces]] of data.entries()){
  assert.equal(r.join(','),csv[r[0]*9+Math.min(8,r[1])]);
  assert.equal(traces.length,4);
  for(const [w,d] of traces.entries()){
    ui.sample.value=s;ui.world.value=w;ui.world.onchange();
    const pair=[d.demand,d.early];
    const span=Math.max(...pair.map(x=>x.log.length));
    assert.equal(ui.time.max,span-1);
    assert.equal([...ui.launch.innerHTML.matchAll(/<tr>/g)].length,d.early.launches.length);
    assert.deepEqual([...ui.score.innerHTML.matchAll(/<b>(\d+)/g)].map(m=>+m[1]),
                     [d.immediate,d.zero,...pair.map(x=>x.cycles)]);
    for(let i=0;i<span;i++){
      ui.time.value=i;ui.time.oninput();
      assert.equal(ui.clock.textContent,'t '+(d.begin+i)+' · READY '+d.ready[(d.begin+i)%64]);
      for(const k of ['demand','early']){
        const row=d[k].log[i];
        const info=ui[k[0]+'info'].textContent;
        assert.ok(ui[k].innerHTML.includes('aria-pressed="true" data-step="'+i+'">'+(row?row[2]:'·')+'</button>'));
        if(row){
          assert.ok(info.includes(row[1]===-1?'idle port':'read W'+row[1]));
          assert.ok(info.endsWith(!row[4]?'blocked':row[2]==='W'?'wait':row[2]==='L'?'load hold':'grant'));
          clocks++;
        }else assert.equal(info,'No further issue decisions');
      }
    }
    ui.miss.onclick();
    assert.equal(ui.time.value,Math.min(...pair.map(x=>x.log.findIndex(r=>r[2]==='M'))));
    ui.demand.onclick({target:{dataset:{step:'0'}}});
    ui.prev.onclick();assert.equal(ui.time.value,0);
    ui.next.onclick();assert.equal(ui.time.value,1);
  }
}
ui.switcher.onclick();
assert.match(ui.verdict.textContent,/2 clocks later/);
assert.match(ui.reason.textContent,/22 to 23 .*21 to 25/);
console.log(clocks,'port observations across',data.length*4,'paired jobs');
