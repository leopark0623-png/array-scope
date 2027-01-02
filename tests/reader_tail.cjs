const assert=require('node:assert/strict');
const html=require('node:fs').readFileSync('byte-replay.html','utf8');
const n={};
for(const [,id] of html.matchAll(/ id="(\w+)"/g)){
  assert(!n[id]);
  n[id]={};
}
const code=html.split('<script>').at(-1).split('</script>')[0];
require('node:vm').runInNewContext(code,{document:{getElementById:id=>n[id]}});
const data=JSON.parse(code.split('const phases=')[1].split(';')[0]);
assert.equal(data.length,30);
assert.match(n.handoffStatus.textContent,/608 · 54 clocks/);
assert.match(n.slots.innerHTML,/488.*Store wins.*548.*Store wins/);
for(const [i,p] of data.entries()){
  n.phasePick.value=String(i);
  n.phasePick.oninput();
  assert.equal(n.phaseNumber.textContent,String(i));
  assert.equal(n.handoffStatus.textContent,'Finish '+Math.max(p.commit,p.release)+' · '+
               Math.max(0,p.release-p.commit)+' clocks after final publication');
  assert.equal((n.slots.innerHTML.match(/Read accepted/g)||[]).length,4);
  assert.equal((n.slots.innerHTML.match(/Store wins/g)||[]).length,p.lost.length);
  for(const t of p.taken.concat(p.lost)) assert(n.slots.innerHTML.includes('<th>'+t+'</th>'));
  for(const bar of [n.producerSpan,n.readerSpan]){
    const [left,width]=bar.style.match(/[\d.]+/g).map(Number);
    assert(left>=0&&width>0&&left+width<=100);
  }
}
n.phaseFast.onclick();
assert.equal(n.phasePick.value,'9');
assert.match(n.handoffStatus.textContent,/554 · 0 clocks/);
n.phaseSlow.onclick();
assert.equal(n.phasePick.value,'8');
console.log('30 phases and both handoff presets passed in a mock DOM');
