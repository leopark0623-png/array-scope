// Run the page logic against a minimal DOM. No browser rendering is assumed.
const fs=require('node:fs'),assert=require('node:assert/strict'),vm=require('node:vm');
const html=fs.readFileSync('pause-frontier.html','utf8');
const nodes=Object.fromEntries([...html.matchAll(/id="(\w+)"([^>]*)>/g)].map(([,id,attrs])=>
  [id,{value:attrs.match(/value="(-?\d+)"/)?.[1]??'',checked:false}]));
nodes.data.textContent=html.split('id="data">')[1].split('</script>')[0];
const d=JSON.parse(nodes.data.textContent);
nodes.sample.value='18';nodes.width.value='16';
const ctx={document:{getElementById:id=>nodes[id]}};
vm.runInNewContext(html.split('<script>')[1].split('</script>')[0],ctx);
function check(local,global,elapsed,loss,report){
  assert.equal(nodes.local.textContent,String(local));
  assert.equal(nodes.global.textContent,String(global));
  assert.equal(nodes.actual.textContent,String(elapsed));
  assert.equal(nodes.loss.textContent,String(loss));
  assert.ok(nodes.detail.textContent.includes('Report '+report+' '));
}
check(588,1350,58510,1106,962);
nodes.tight.onclick();
check(572,1704,59108,1704,962);
nodes.localCase.onclick();
check(572,1704,58052,552,962);
nodes.relax.onclick();
check(588,1350,58088,588,962);
nodes.peakCase.onclick();
check(588,1350,58622,1350,922);
nodes.absent.checked=true;nodes.absent.oninput();
assert.match(nodes.detail.textContent,/No report.*20, 35, 54/);
nodes.fixed.onclick();
assert.equal(nodes.bins.textContent,'1');
nodes.cap.value=745;nodes.cap.oninput();
assert.match(nodes.verdict.textContent,/No feasible plan/);
assert.equal(nodes.actual.textContent,'—');
nodes.farCase.onclick();
assert.equal(nodes.phase.value,300);
const reference=new Map();
let count=0;
for(const [m,curves] of Object.entries(d.curves)){
  nodes.sample.value=m;
  for(const [width,points] of Object.entries(curves)){
    nodes.width.value=width;
    for(const policy of points){
      nodes.points.onclick({target:{dataset:{limit:policy.window}}});
      assert.equal(+nodes.global.textContent,policy.full);
      assert.equal(+nodes.local.textContent,policy.window);
      assert.equal(+nodes.bins.textContent,Object.keys(policy.branches).length);
      assert.ok(!nodes.chart.innerHTML.includes('NaN'));
      for(const phase of [0,300,762,2015,2016,2017,2111]){
        for(const c of [2,17,18,23,24,63,64]){
          const key=phase*65+c;
          if(!reference.has(key))reference.set(key,d.starts[phase]+ctx.reference((phase+d.starts[phase])%2112,c));
          const best=reference.get(key);
          for(const e of [-2,-1,0,1,2]){
            const run=ctx.run(policy,phase,c,e,false),loss=run.elapsed-best;
            assert.deepEqual(run.plan,policy.branches[run.bin]);
            assert.ok(loss>=0 && loss<=policy.full);
            if(phase>=2015 && phase<=2017)assert.ok(loss<=policy.window);
            count++;
          }
        }
      }
    }
  }
}
console.log(count,'timing comparisons, all frontier controls, missing and infeasible cases passed');
