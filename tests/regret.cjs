'use strict';
const assert=require('node:assert/strict');
const fs=require('node:fs');
const vm=require('node:vm');
const read=name=>fs.readFileSync(__dirname+'/../'+name,'utf8');
const page=read('regret.html');
const csv=read('examples/regret.csv').trimEnd().split('\n').slice(1);
const ui={};
for(const [,id] of page.matchAll(/ id="(\w+)"/g)) ui[id]={setAttribute(k,v){this[k]=v;}};
ui.records.textContent=page.match(/id="records"[^>]*>(.+?)<\/script>/)[1];
const data=JSON.parse(ui.records.textContent);
vm.runInNewContext(page.match(/<script>([\s\S]*?)<\/script>/)[1],
                   {document:{getElementById:id=>ui[id]}});
assert.equal(ui.pick.value,'445');
assert.match(ui.step.textContent,/Clock 23 · Wait/);
assert.deepEqual(Object.keys(data),Array.from(page.matchAll(/<option value="(\d+)"/g),m=>m[1]).sort((a,b)=>a-b));
let count=0;
for(const [id,[row,sets]] of Object.entries(data)){
    assert.equal(row.join(','),csv[id]);
    ui.pick.value=id;
    ui.pick.onchange();
    for(const [m,mode] of ['range','expire','probe'].entries()){
        ui[mode].onclick();
        const events=sets[mode],offset=10+8*m;
        const gap=row[offset]-row[9];
        assert.equal(ui.next.disabled,!gap);
        assert.equal(ui[mode]['aria-pressed'],'true');
        let last=row[9];
        const positive=[];
        for(const [i,[t,action,lo,hi,a,b,x,y,left,right]] of events.entries()){
            ui.slide.value=String(i);
            ui.slide.oninput();
            assert.equal(x,last);
            assert.ok(y>=x);
            last=y;
            assert.ok(ui.step.textContent.startsWith('Clock '+t+' · '));
            assert.equal(ui.delta.textContent,'+'+(y-x)+' clocks');
            assert.equal(ui.samples.textContent.includes('(expired)'),mode==='expire' && Math.max(a,b)>8);
            assert.ok(ui.compare.innerHTML.includes('Before · '+x+' clocks</b>Waits '+(left.join(', ')||'none')));
            assert.ok(ui.compare.innerHTML.includes('After · '+y+' clocks</b>Waits '+(right.join(', ')||'none')));
            if(y>x){
                positive.push(i);
                assert.ok(ui.cmd.textContent.endsWith('--witness '+id+' '+mode+' '+t));
                assert.equal(right.includes(t),action==='defer');
            }else assert.ok(!ui.cmd.textContent.includes('--witness'));
            count++;
        }
        assert.equal(last,row[offset]);
        assert.equal(positive.length,row[offset+5]);
        for(const i of positive){
            ui.next.onclick();
            assert.equal(ui.slide.value,String(i));
        }
    }
}
console.log('Verified',count,'decision views and loss navigation');
