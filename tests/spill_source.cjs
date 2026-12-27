'use strict';
const fs=require('node:fs'),vm=require('node:vm'),assert=require('node:assert/strict');
const read=f=>fs.readFileSync(f,'utf8'),html=read('trace-reader.html');
const ids=[...html.matchAll(/ id="(\w+)"/g)].map(m=>m[1]);
const dom=new Map(ids.map(id=>[id,{}]));
assert.equal(dom.size,ids.length);
const el=id=>dom.get('ss'+id);
el('Old').value='6';el('New').value='4';
const scripts=[...html.matchAll(/<script src="(examples\/spill_source[^"]+)"/g)].map(m=>read(m[1]));
assert.equal(scripts.length,2);
const data=vm.runInNewContext(scripts.join('\n')+'\nspillSourceData',{document:{getElementById:id=>dom.get(id)}});
const svg='examples/spill_source.svg';
if(process.argv.includes('--write'))fs.writeFileSync(svg,el('Chart').innerHTML+'\n');
assert.equal(read(svg),el('Chart').innerHTML+'\n');
assert.match(read(svg),/Drain wins by 10 clocks.*KRKR.*>76<.*KKKK.*>66</);
el('Gain').onclick();
assert.match(el('Why').textContent,/Overlap wins by 18 clocks/);
el('Loss').onclick();
assert.equal(read(svg),el('Chart').innerHTML+'\n');
let wins=0,draws=0,losses=0;
for(const n of [1,4,8,12,20,32]){
  el('New').value=String(n);el('New').onchange();
  assert.equal(data[n].length,61);
  for(let old=4;old<=64;old++){
    el('Old').value=String(old);el('Old').oninput();
    const chart=el('Chart').innerHTML;
    assert.doesNotMatch(chart,/undefined|NaN|Infinity/);
    assert.equal(el('Time').textContent,String(old));
    assert.ok(el('CLI').textContent.endsWith('--case '+old+' '+n));
    const [a,b]=data[n][old-4],d=b[0]-a[0];
    for(const [cycles,waits,install,route] of [a,b]){
      assert.match(route,/^[YKR]{4}$/);
      for(const v of [cycles,waits,install,route])assert.ok(chart.includes('>'+v+'</text>'));
    }
    assert.equal(d<0,n===4 && old>=5 && old<=10);
    const title=d===0?'Tie':(d>0?'Overlap':'Drain')+' wins by '+Math.abs(d)+' clocks';
    assert.ok(el('Why').textContent.startsWith(title+'.'));
    assert.ok(chart.includes('>'+title+'</text>'));
    if(d<0)losses++;else if(d>0)wins++;else draws++;
  }
}
assert.deepEqual([wins,draws,losses],[342,18,6]);
console.log('366 paired schedules and both controls verified');
