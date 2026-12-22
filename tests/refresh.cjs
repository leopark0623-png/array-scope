'use strict';
const assert=require('node:assert/strict');
const fs=require('node:fs');
const vm=require('node:vm');
const read=name=>fs.readFileSync(__dirname+'/../'+name,'utf8');
const page=read('refresh.html');
const csv=read('examples/refresh.csv').trimEnd().split('\n').slice(1);
const ui={};
for(const [,id] of page.matchAll(/ id="(\w+)"/g)) ui[id]={setAttribute(k,v){this[k]=v;}};
ui.records.textContent=page.match(/id="records"[^>]*>(.+?)<\/script>/)[1];
const data=JSON.parse(ui.records.textContent);
vm.runInNewContext(page.match(/<script>([\s\S]*?)<\/script>/)[1],
                   {document:{getElementById:id=>ui[id]}});
const [rows,steps]=data;
assert.equal(ui.pick.value,'445');
assert.equal(rows.length,1296);
assert.equal(steps.length,469);
assert.deepEqual(rows.map(r=>r.join(',')),csv);
assert.deepEqual(steps.map(r=>r.join(',')),read('examples/interventions.csv').trimEnd().split('\n').slice(1));
let count=0;
for(const row of rows){
    ui.pick.value=row[0];
    ui.pick.onchange();
    const costs=steps.filter(s=>s[0]===+row[0]);
    assert.equal(ui.slider.disabled,costs.length===0);
    assert.equal(ui.slider.value,String(costs.length));
    assert.equal(costs.length,+row[11]);
    assert.ok(ui.cmd.textContent.endsWith(' '+row[0]));
    assert.ok(ui.params.textContent.includes('Ready '+row[4]+' ·'));
    if(costs.length){
        assert.equal(+row[13],costs[0][2]);
        assert.ok(ui.observe.textContent.startsWith('Delay from clock '+row[13]+' '));
    }
    let end=+row[9];
    for(let k=0;k<=costs.length;k++){
        ui.slider.value=String(k);
        ui.slider.oninput();
        if(k){
            const [id,b,t,x,y,delta]=costs[k-1];
            assert.equal(b,k);
            assert.equal(end,x);
            assert.equal(y-x,delta);
            assert.ok(ui.reading.textContent.startsWith('At clock '+t+', budget '+k+' '));
            end=y;
        }
        if(k===Math.min(1,costs.length))assert.equal(end,+row[16]);
        assert.ok(ui.metrics.innerHTML.includes('Selected<b>'+end+'</b>'));
        assert.equal((ui.bars.innerHTML.match(/ chosen/g)||[]).length,1);
        count++;
    }
    assert.equal(end,+row[10]);
}
for(const [k,id] of [['win',445],['stable',984],['harm',988]]){
    ui[k].onclick();
    assert.equal(ui.pick.value,String(id));
}
console.log('Checked',count,'budget selections across',rows.length,'workloads');
