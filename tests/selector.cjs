const fs=require('node:fs'), vm=require('node:vm'), assert=require('node:assert/strict');
const page=fs.readFileSync('selector.html','utf8');
assert.doesNotMatch(page,/<script src=/);
const nodes={};
for(const [,id] of page.matchAll(/ id="(\w+)"/g)){
  assert.ok(!nodes[id]);nodes[id]={};
}
const source=page.match(/<script>([\s\S]+?)<\/script>/)[1];
const cases=vm.runInNewContext(source+'\ncases',{document:{getElementById:id=>nodes[id]}});
const {scenario,phase,events,scores,detail,timeline,summary}=nodes;
assert.equal(cases.length,5);
assert.equal(cases[0].rows[+phase.value].mask,'00110');
const fields=s=>Array.from(s.matchAll(/<td>([+-]?\d+)<\/td>/g),m=>Number(m[1]));
let views=0;
for(const [i,c] of cases.entries()){
  scenario.value=String(i);
  scenario.onchange();
  assert.equal(c.rows[+phase.value].results[3].cycles,c.worst[3]);
  assert.equal((phase.innerHTML.match(/<option/g)||[]).length,c.rows.length);
  assert.ok(summary.textContent.includes(String(c.worst[3]-c.worst[4])));
  for(const [j,row] of c.rows.entries()){
    phase.value=String(j);phase.onchange();views++;
    const r=row.results,a=r[3],b=r[4];
    assert.deepEqual(fields(scores.innerHTML),Array.from(r).flatMap((x,k)=>[c.worst[k],x.cycles]));
    assert.deepEqual(fields(events.innerHTML),['read','grant','accept'].flatMap(k=>[a[k],b[k],b[k]-a[k]]));
    const tracks=Array.from(timeline.innerHTML.matchAll(/<div class="band">(.+?)<\/div>/g),m=>m[1]);
    assert.equal(tracks.length,2);
    for(const [id,x] of [a,b].entries()){
      assert.ok(detail.innerHTML.includes(c.programs[3+id]));
      const seg=Array.from(tracks[id].matchAll(/title="(\d+)" style="width:([.\d]+)%"/g));
      assert.equal(seg.length,14);
      assert.equal(+seg[0][1],2+x.prefix.length);
      assert.equal(seg.reduce((sum,m)=>sum+Number(m[1]),0),x.cycles);
      for(const m of seg)assert.ok(Math.abs(+m[2]-100*m[1]/Math.max(a.cycles,b.cycles))<1e-8);
    }
    for(let k=0;k<6;k++)assert.equal(Math.max(...c.rows.map(y=>y.results[k].cycles)),c.worst[k]);
  }
}
assert.equal(views,22);
console.log('Verified',views,'selector views, event shifts and timeline lengths');
