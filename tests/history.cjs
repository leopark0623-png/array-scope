'use strict';
const assert=require('node:assert/strict');
const fs=require('node:fs');
const vm=require('node:vm');
const read=name=>fs.readFileSync(__dirname+'/../'+name,'utf8');
const page=read('history.html');
const csv=read('examples/history.csv').trimEnd().split('\n').slice(1);
const ui={};
for(const [,id] of page.matchAll(/ id="(\w+)"/g)) ui[id]={setAttribute(k,v){this[k]=v;}};
ui.records.textContent=page.match(/id="records"[^>]*>(.+?)<\/script>/)[1];
const data=JSON.parse(ui.records.textContent);
vm.runInNewContext(page.match(/<script>([\s\S]*?)<\/script>/)[1],
                   {document:{getElementById:id=>ui[id]}});
assert.equal(data.rows.length,48);
assert.equal(csv.length,6);
const summary=csv.map(line=>line.split(','));
assert.equal(ui.cyclesV.textContent,'21 cycles (-2)');
assert.equal(ui.cyclesR.textContent,'23 cycles (0)');
assert(ui.setR.textContent.includes('441'));
assert(!ui.setV.textContent.includes('441'));
ui.b2.onclick();
assert.equal(ui.cyclesR.textContent,'21 cycles (-2)');
ui.stale.onclick();
assert.equal(ui.cyclesV.textContent,'36 cycles (+17)');
assert.equal(ui.banner.className,'warn');
ui.clear.onclick();
assert.equal(ui.cyclesR.textContent,'19 cycles (0)');
assert.equal(ui.cyclesV.textContent,'19 cycles (0)');
ui.stable.onclick();
assert.equal(ui.cyclesR.textContent,'21 cycles (-2)');
const results=new Map();
for(const [p,word,t,r,v,safe,R,V] of data.rows){
  assert.equal(r,parseInt(word,2));
  assert.equal(R,Number(!t&&!!(r&1)));
  assert.equal(V,Number(!(v&5)));
  assert.equal(V,safe);
  ui.hidden.onclick();
  ui.prior.value=p;
  ui.prior.onchange();
  for(let j=0;j<3;j++)if(ui['b'+j].textContent!==word[j])ui['b'+j].onclick();
  for(const [name,n] of [['t',t],['v',v],['b',r]]){
    assert.equal(parseInt([0,1,2].map(j=>ui[name+j].textContent).join(''),2),n);
  }
  for(const [q,times] of Object.entries(data.times)){
    assert.equal(times.length,257);
    for(const trust of [false,true]){
      if(p===q&&!trust)continue;
      const group=p===q?'stable':trust?'unannounced':'invalidated';
      for(let i=0;i<256;i++){
        const [a,b]=times[i];
        for(const [m,use] of [['R',R],['V',V]]){
          const key=m+group, row=results.get(key)||[0,0,0,0,0,0,0];
          const d=trust&&use?b-a:0;
          row[0]++;row[2+Math.sign(d)]++;
          row[4]=Math.min(row[4],d);row[5]=Math.max(row[5],d);row[6]+=d;
          results.set(key,row);
        }
      }
      ui.next.value=q;ui.trust.checked=trust;ui.trust.onchange();
      ui.word.value='0';ui.word.oninput();
      assert.equal(ui.bits.textContent,'00000000');
      assert(ui.cyclesV.textContent.startsWith(times[0][Number(trust&&!!V)]+' cycles'));
    }
  }
}
for(const [m,g,...numbers] of summary)assert.deepEqual(results.get(m+g),numbers.map(Number));
console.log('Verified history selectors, prior pins, stress replay and all six C++ summaries');
