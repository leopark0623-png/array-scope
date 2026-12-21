const fs=require('node:fs'),vm=require('node:vm'),assert=require('node:assert/strict');
const html=fs.readFileSync('pressure.html','utf8'),ui={};
for(const [,id] of html.matchAll(/ id="([a-z]+)"/g))ui[id]={setAttribute(k,v){this[k]=v}};
const buttons=Array.from({length:17},()=>({focus(){}}));
ui.ticks.style={};
ui.rail.querySelectorAll=()=>buttons;
const ctx=vm.createContext({document:{getElementById:id=>ui[id]}});
for(const name of ['disturbance','pressure'])
  vm.runInContext(fs.readFileSync('examples/'+name+'.js','utf8'),ctx);
vm.runInContext(html.split('<script>')[1].split('</script>')[0],ctx);
const {rows,labels,plans}=vm.runInContext('pressure',ctx);
const {cases,waits}=vm.runInContext('study',ctx);
assert.equal(rows.length,60);
assert.equal(new Set(rows.map(r=>r.key.join())).size,60);
assert.equal(new Set(labels.map(t=>t.join())).size,17);
assert.match(ui.result.textContent,/483 → 478 clocks · saved/);
assert.match(ui.end.innerHTML,/Last store at 477 .*published at 482/);
assert.match(ui.end.innerHTML,/Last store at 475 .*published at 477/);
ui.cost.onclick();
assert.match(ui.result.textContent,/477 → 482 clocks · new miss/);
assert.match(ui.target.textContent,/prefetch denied at 404.*demand denied at 435/);
for(const [p,control,late,saved,lost] of [[1,'protect',144,61,0],[2,'fewest',113,97,5]]){
  ui[control].onclick();
  assert.equal(ui.miss.textContent,late+' / 1020');
  assert.equal(+ui.saved.textContent,saved);assert.equal(+ui.lost.textContent,lost);
  const extra=[0,0,0,0];
  let misses=0,old=0,newLoss=0;
  for(const [i,row] of rows.entries()){
    ui.start.value=String(i);ui.start.onchange();
    const c=cases.find(v=>v.key.join()===row.key.join());
    assert.equal(row.addr,c.index);
    assert.equal(row.start,c.reset+1+waits[c.index]);
    assert.equal(ctx.total(row,0,-1),c.clocks);
    assert.ok(ctx.total(row,p,-1)<=479);
    assert.ok(ui.policy.textContent.includes(plans[p-1][row.addr].join(' / ')));
    const events=c.events.filter(e=>e[6]===2);
    assert.equal(events.length,17);
    for(const [j,e] of events.entries()){
      buttons[j].onclick();
      assert.equal(+ui.beat.value,j);
      const base=row.trials[0][1][j],sel=row.trials[p][1][j];
      assert.equal(base[0],e[0]);assert.equal(base[1],e[1]);assert.equal(base[2],e[7]);
      assert.equal(ctx.total(row,0,j),e[5]);
      const end=row.start+101+sel.slice(3).reduce((a,b)=>a+b,0);
      assert.ok(sel[1]>sel[0] && sel[0]>=row.start);
      assert.equal((end-1+row.key[2])%5,4);
      assert.equal((end-2-sel[6]+row.key[1])%2,1);
      assert.ok(ui.result.textContent.startsWith(e[5]+' → '+end+' clocks'));
      assert.equal((ui.ticks.innerHTML.match(/>K</g)||[]).length,2);
      assert.equal((ui.ticks.innerHTML.match(/>C</g)||[]).length,2);
      assert.equal((ui.ticks.innerHTML.match(/>\+</g)||[]).length,base[6]+sel[6]);
      if(e[5]>479){
        old++;
        extra.forEach((_,m)=>extra[m]+=base[m+3]-row.trials[0][0][m]);
      }else if(end>479)newLoss++;
      misses+=end>479;
    }
  }
  assert.deepEqual(extra,[498,328,6,468]);
  assert.deepEqual([old,misses,newLoss],[205,late,lost]);
}
console.log('Checked 2,040 matched retry comparisons, deadline counts and phase totals');
