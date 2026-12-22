'use strict';
const assert=require('node:assert/strict');
const fs=require('node:fs');
const vm=require('node:vm');
const read=name=>fs.readFileSync(__dirname+'/../'+name,'utf8');
const page=read('offer.html');
const cases=read('examples/offer.csv').trimEnd().split('\n').slice(1);
const trials=read('examples/offer_trials.csv').trimEnd().split('\n').slice(1);
const ui={};
for(const [,id] of page.matchAll(/ id="(\w+)"/g)) ui[id]={setAttribute(k,v){this[k]=v;}};
ui.records.textContent=page.match(/id="records">(.+?)<\/script>/)[1];
const [data,records]=JSON.parse(ui.records.textContent);
vm.runInNewContext(page.match(/<script>([\s\S]*?)<\/script>/)[1],
                   {document:{getElementById:id=>ui[id]}});
const ids=Array.from(page.matchAll(/option value="(\d+)"/g),m=>m[1]);
assert.deepEqual(ids.sort(),Object.keys(data).sort());
assert.equal(ui.pick.value,'404');
assert.equal(ui.term.value,'2');
for(const [skip,key] of [[1,'delayed'],[0,'ordinary']]){
  ui[key].onclick();
  assert.equal(ui[key]['aria-pressed'],'true');
  assert.equal(ui.score.textContent,(skip?64:62)+' distinct traces / 64 flights');
  for(const [idx,row] of records[skip].entries()){
    assert.equal([skip,...row.slice(0,5)].join(','),trials[64*skip+idx]);
  }
  const cells=Array.from(ui.events.innerHTML.matchAll(/<td[^>]*>(.*?)<\/td>/g),m=>m[1]);
  assert.equal(cells.length,15);
  for(let k=0;k<3;k++){
    const expected=skip?[k===0?'Hold 0':'·',k===2?'Take 1':'Take 0',k===2?'Take 0':'Take 1']:
                         ['Hold 0','Take 0','Take 1'];
    assert.deepEqual(cells.slice(k*5+1,k*5+4),expected);
  }
}
let count=0;
for(const id of ids){
  ui.pick.value=id;ui.pick.onchange();
  const [row,modes]=data[id];
  assert.equal(row.join(','),cases[+id]);
  assert.equal(+ui.term.max,row[2]);
  for(let q=0;q<row[2];q++){
    ui.term.value=String(q+1);ui.term.oninput();
    const cards=ui.cards.innerHTML.split('<article>').slice(1);
    assert.equal(cards.length,3);
    for(const [j,name] of ['accept','offer','clear'].entries()){
      const [i,due,f,t,c,s,bad]=modes[name][0][q];
      const panel=cards[j];
      assert.ok(panel.includes('Issue '+i+' · Due '+due+' · Offer '+f+' · Take '+t+' · Collect '+c));
      assert.ok(panel.includes('Flight '+(due-i)+' + queue '+(f-due)+' + held '+(t-f)+' = '+(t-i)+' elapsed'));
      assert.ok(panel.includes(s?'Sample '+s+(bad?' · overestimate':' · exact'):'Skipped'));
      assert.ok(panel.includes(row[11+j]+' job clocks'));
      count++;
    }
  }
  ui.next.onclick();assert.equal(+ui.term.value,row[2]);
  ui.prev.onclick();assert.equal(+ui.term.value,row[2]-1);
}
console.log('Verified 128 trials and',count,'read records in',ids.length,'cases');
