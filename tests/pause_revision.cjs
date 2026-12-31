// Exercise the shipped offline code without a browser or third-party packages.
const fs=require('node:fs'), vm=require('node:vm'), assert=require('node:assert/strict');
const html=fs.readFileSync('pause-revision.html','utf8');
const nodes=Object.fromEntries([...html.matchAll(/id="(\w+)"([^>]*)>/g)].map(([,id,attrs])=>
  [id,{value:attrs.match(/value="(-?\d+)"/)?.[1]??''}]));
nodes.data.textContent=html.split('id="data">')[1].split('</script>')[0];
nodes.mode.value='revise';
const ctx={document:{getElementById:id=>nodes[id]}};
vm.runInNewContext(html.split('<script>')[1].split('</script>')[0],ctx);
const d=JSON.parse(nodes.data.textContent);
assert.equal(nodes.actual.textContent,'58312');
assert.equal(nodes.note.textContent,'Revision finishes 44 clocks later on this batch.');
nodes.edge.onclick();
assert.match(nodes.readout.textContent,/943 → bin 58/);
assert.equal(nodes.actual.textContent,'57500');
nodes.edge.onclick();
assert.match(nodes.readout.textContent,/944 → bin 59/);
assert.equal(nodes.actual.textContent,'57632');
nodes.late.onclick();
assert.equal(nodes.peak.textContent,'562');
assert.equal(nodes.next.textContent,'After 22');
let count=0;
for(const key of ['revise','wait','delay']){
  nodes.mode.value=key;
  nodes.mode.oninput();
  for(const p of d[key]){
    nodes.job.value=p.locked;
    nodes.job.oninput();
    nodes.worst.onclick();
    assert.equal(+nodes.actual.textContent-nodes.ideal.textContent,p.peak);
    assert.equal(nodes.rail.innerHTML.split('<i ').length,65);
    assert.ok(nodes.chart.innerHTML.includes('<polyline'));
    let high=0,common=0;
    for(let c=2;c<=64;c++) for(let e=-2;e<=2;e++){
      const r=ctx.run(p,c,e);
      assert.equal(r.plan.length,3);
      assert.ok(r.plan.every((j,i)=>j>=3 && j<=63 && (!i || j>r.plan[i-1])));
      const prefix=r.plan.filter(j=>j<=p.locked);
      assert.deepEqual(prefix,p.fallback.filter(j=>j<=p.locked));
      if(p.wait)assert.equal(prefix.length,0);
      assert.ok(p.branches[r.bin]);
      assert.ok(r.extra>=0);
      high=Math.max(high,r.extra);
      common=Math.max(common,ctx.run(p,c,e,true).extra);
      count++;
    }
    assert.equal(high,p.peak);
    assert.equal(common,p.frozen);
  }
}
assert.ok(d.delay.every((p,i)=>!i||p.peak>=d.delay[i-1].peak));
assert.equal(count,52920);
console.log(count,'replays, peak search, sensor boundary and delay controls passed');
