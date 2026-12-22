'use strict';
const assert=require('node:assert/strict');
const fs=require('node:fs');
const vm=require('node:vm');
const read=name=>fs.readFileSync(__dirname+'/../'+name,'utf8');
const page=read('directory.html');
const csv=read('examples/directory.csv').trimEnd().split('\n').slice(1);
const ui={};
for(const [,id] of page.matchAll(/ id="(\w+)"/g)) ui[id]={setAttribute(k,v){this[k]=v;}};
ui.records.textContent=page.match(/id="records"[^>]*>(.+?)<\/script>/)[1];
const data=JSON.parse(ui.records.textContent);
vm.runInNewContext(page.match(/<script>([\s\S]*?)<\/script>/)[1],
                   {document:{getElementById:id=>ui[id]}});
let clocks=0;
const sum=(log,i)=>log.reduce((n,row)=>n+row[i],0);
for(const [id,cases] of Object.entries(data)){
  assert.equal(cases.length,9);
  for(const [k,[r,traces]] of cases.entries()){
    assert.equal(r.join(','),csv[+id*9+k]);
    const scan=traces.slice(0,4).flatMap(t=>t.scan);
    const indexed=traces.slice(0,4).flatMap(t=>t.indexed);
    assert.deepEqual(r.slice(6,12),[scan.length,sum(scan,0),sum(indexed,0),sum(indexed,1),sum(scan,2),sum(indexed,2)]);
    assert.equal(r[16],indexed.filter((x,i)=>x[2]>scan[i][2]).length);
    assert.deepEqual(r.slice(17),[sum(traces[4].scan,2),sum(traces[4].indexed,2)]);
    const key={15:'mid',26:'small',62:'wide',101:'change'}[id];
    ui[key].onclick();
    ui.lead.value=String(k);
    ui.lead.oninput();
    for(const [w,t] of traces.entries()){
      ui.world.value=String(w);
      ui.world.onchange();
      for(let j=0;j<t.scan.length;j++){
        ui.chart.onclick({target:{closest:()=>({dataset:{clock:String(j)}})}});
        assert.equal(ui.time.value,String(j));
        assert.equal(ui.clock.textContent,'Decision clock '+(j+t.begin));
        assert.equal((ui.chart.innerHTML.match(/aria-pressed="true"/g)||[]).length,1);
        assert.ok(ui.chart.innerHTML.includes('aria-pressed="true" data-clock="'+j+'"'));
        const qty=(n,label)=>n+' '+label+(n===1?'':'s');
        const a=t.scan[j],b=t.indexed[j];
        assert.equal(ui.choice.textContent,'Clock '+(j+t.begin)+' · Scan '+qty(a[2],'word')+' from '+qty(a[0],'row')+' · Indexed '+qty(b[2],'word')+' from '+qty(b[1],'offset')+' and '+qty(b[0],'row'));
        clocks++;
      }
    }
  }
}
console.log('Verified '+clocks+' decision clocks across 180 profiles');
