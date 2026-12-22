'use strict';
const assert=require('node:assert/strict');
const fs=require('node:fs');
const vm=require('node:vm');
const read=name=>fs.readFileSync(__dirname+'/../'+name,'utf8');
const page=read('preview.html');
const csv=read('examples/preview.csv').trimEnd().split('\n').slice(1);
const ui={};
for(const [,id] of page.matchAll(/ id="(\w+)"/g)) ui[id]={setAttribute(k,v){this[k]=v;}};
ui.records.textContent=page.match(/id="records"[^>]*>(.+?)<\/script>/)[1];
const data=JSON.parse(ui.records.textContent);
vm.runInNewContext(page.match(/<script>([\s\S]*?)<\/script>/)[1],
                   {document:{getElementById:id=>ui[id]}});
assert.equal(ui.pick.value,'15');
assert.equal(ui.slider.value,'4');
assert.equal(data.length,120);
assert.equal(csv.length,data.length);
for(const [id,[row,d]] of data.entries()){
  assert.equal(row.join(','),csv[id]);
  ui.pick.value=String(id);
  ui.pick.onchange();
  assert.equal(d.policies.length,9);
  for(const [i,p] of d.policies.entries()){
    ui.slider.value=String(i);
    ui.slider.oninput();
    assert.equal(ui.loss.textContent,'Worst gap +'+p.loss);
    assert.equal(p.loss,row[i+10]);
    assert.equal(p.loss,Math.max(...p.cycles.map((c,j)=>c-d.best[j])));
    if(i) assert.ok(p.loss<=d.policies[i-1].loss);
    const panels=ui.cases.innerHTML.split('<article>').slice(1);
    assert.equal(panels.length,4);
    panels.forEach((panel,j)=>{
      assert.ok(panel.includes('<strong>'+p.cycles[j]+' clocks <em>+'+(p.cycles[j]-d.best[j])+'</em>'));
      assert.ok(panel.includes('Offline best '+d.best[j]+' ·'));
      assert.ok(panel.includes('Wait clocks '+(p.waits[j].join(', ')||'none')+'</article>'));
    });
    assert.equal((ui.signals.innerHTML.match(/class="hidden"/g)||[]).length,2*(8-i));
    if(id===15 && i===4) assert.match(ui.note.textContent,/Issue at clock 3/);
    if(id===15 && i===5) assert.match(ui.note.textContent,/Wait for RX 1. Issue for RX 2/);
  }
}
for(const [key,id] of Object.entries({exact:15,partial:11,residual:101})){
  ui[key].onclick();
  assert.equal(ui.pick.value,String(id));
  assert.equal(ui[key]['aria-pressed'],'true');
}
console.log('Checked 1080 READY preview selections and four outcomes per selection');
