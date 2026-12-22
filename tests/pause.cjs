'use strict';
const assert=require('node:assert/strict');
const fs=require('node:fs');
const vm=require('node:vm');
const read=name=>fs.readFileSync(__dirname+'/../'+name,'utf8');
const page=read('pause.html');
const csv=read('examples/pause.csv').trimEnd().split('\n').slice(1);
const ui={};
for(const [,id] of page.matchAll(/ id="(\w+)"/g)) ui[id]={setAttribute(k,v){this[k]=v;}};
ui.records.textContent=page.match(/id="records"[^>]*>(.+?)<\/script>/)[1];
const data=JSON.parse(ui.records.textContent);
vm.runInNewContext(page.match(/<script>([\s\S]*?)<\/script>/)[1],
                   {document:{getElementById:id=>ui[id]}});
assert.equal(csv.length,42);
assert.equal(data.length,csv.length);
assert.equal(ui.headline.textContent,'Immediate 19 vs. paused 36 cycles (+17)');
const seen=new Set();
for(const [i,r] of data.entries()){
  const key=r.phase+','+r.cap;
  assert(!seen.has(key));
  seen.add(key);
  ui.phase.value=r.phase;
  ui.cap.value=String(r.cap);
  ui.cap.onchange();
  const fields=csv[i].split(',');
  assert.equal(fields.slice(0,2).join(','),key);
  assert.equal(ui.total.textContent,Number(fields[2]).toLocaleString('en-US'));
  assert.equal(ui.breaches.textContent,Number(fields[12]).toLocaleString('en-US'));
  assert.equal(ui.maxima.textContent,fields.slice(4,6).join(' / '));
  assert.equal(ui.few.disabled,!fields[13]);
  assert.equal(ui.mask.textContent,fields[9]);
  for(const [j,c] of r.cases.entries()){
    ui[['bad','good','few'][j]].onclick();
    assert.equal(ui.mask.textContent,c.mask);
    assert.equal(c.mask.length,24);
    assert(!c.mask.includes('0'.repeat(r.cap+1)));
    assert.equal((ui.track.innerHTML.match(/bit off/g)||[]).length,c.mask.split('0').length-1);
    const d=c.times[1]-c.times[0];
    if(j<2)assert.equal(d,Number(fields[7-j]));
    else {
      assert(d>2);
      assert.equal(c.mask.split('0').length-1,Number(fields[13]));
    }
    for(const [k,events] of c.events.entries()){
      assert.equal(events.length,4);
      assert.equal(events[0][0],7+k);
      assert.equal(events[3][3]+3,c.times[k]);
      for(const [s,u,t,v] of events){
        assert.equal(u,s+Number(r.phase[(s-7)%3]));
        assert(t>=u && v>=t && c.mask[t-8]!=='0');
      }
    }
  }
  for(const [d,n] of Object.entries(r.hist)){
    assert(ui.dist.innerHTML.includes('data-d="'+d+'"'));
    ui.dist.onclick({target:{closest:()=>({dataset:{d}})}});
    assert(ui.count.textContent.includes('on '+n.toLocaleString('en-US')+' READY'));
  }
}
console.log('Checked 42 paired bounds, trace tables and distribution controls');
