// Run the offline inspector with a minimal DOM and verify its five presets.
const assert=require('node:assert/strict'),fs=require('node:fs'),vm=require('node:vm');
const html=fs.readFileSync('sample-time.html','utf8');
const nodes=Object.fromEntries([...html.matchAll(/id="(\w+)"/g)].map(([,id])=>
  [id,{value:0,setAttribute(k,v){this[k]=v}}]));
nodes.data.textContent=html.split('id="data">')[1].split('</script>')[0];
const data=JSON.parse(nodes.data.textContent);
const ctx={document:{getElementById:id=>nodes[id]}};
nodes.early.value=nodes.late.value=2;
vm.runInNewContext(html.split('<script>')[1].split('</script>')[0],ctx);
assert.match(nodes.rows.innerHTML,/<td>750<\/td>/);
assert.match(nodes.rows.innerHTML,/<td>486<\/td>/);
for(const [id,metric] of [['one',1],['all',2]]){
  nodes[id].onclick();
  for(let job=3;job<18;job++){
    nodes.chart.onclick({target:{closest:()=>({dataset:{job}})}});
    assert.ok(nodes.focus.textContent.startsWith('Job '+job+' ·'));
    const row=data.scan[job-3];
    assert.ok(nodes.chart.innerHTML.includes(`Job ${job}, ${row[metric]??'infeasible'}`));
    assert.equal(nodes.focus.textContent.includes('miss'),!row[metric]);
  }
}
let checked=0;
const batches=[[0,2017,64,64,57237],[0,2017,16,32,57499],[0,1059,64,64,57229],
               [1,2016,2,64,57500],[0,381,60,64,57287]];
for(const [i,example] of batches.entries()){
  const [o,p,c,b,expected]=example;
  nodes.scenario.value=i;
  assert.equal(ctx.reference(example),expected);
  for(let d=0;d<4;d++){
    nodes.drop.value=d;nodes.drop.oninput();
    assert.equal(nodes.early.disabled,Boolean(d&1));
    assert.equal(nodes.late.disabled,Boolean(d&2));
    assert.ok(nodes.summary.textContent.includes(String(expected)));
    assert.ok(nodes.rows.innerHTML.includes(`<td>${data.designs.bit[b===64?'peaks':'stress'][d][1]}</td>`));
    for(let e=-2;e<=2;e++)for(let f=-2;f<=2;f++){
      for(const policy of Object.values(data.designs)){
        const delays=[0,...Array(64).fill(0)];
        let elapsed=data.starts[o][p];
        const step=j=>data.warm[j<=c||j>b?o:1-o][(elapsed+p)%2112];
        for(let j=3;j<=18;j++){delays[j]=step(j);elapsed+=delays[j]}
        const u=d&1?-1:Math.floor((delays[policy.job]+e)/16);
        const v=d&2?-1:Math.floor((delays[18]+f)/16);
        const plan=policy.plans[[policy.encoder[u]??u,v]];
        assert.ok(plan);
        for(let j=19;j<=64;j++)elapsed+=step(j)+(plan.includes(j)?2:0);
        const got=ctx.replay(policy,example,d,e,f);
        assert.equal(got.elapsed,elapsed);
        assert.equal(String(got.plan),String(plan));
        checked++;
      }
    }
  }
}
console.log(checked,'batch replays and 30 chart selections passed');
