// Check the offline page logic in a minimal DOM. Recompute suffix timing
// from the job-level calendar and compare every available report combination.
const fs=require('node:fs'),vm=require('node:vm'),assert=require('node:assert/strict');
const html=fs.readFileSync('pause-history.html','utf8');
const nodes=Object.fromEntries([...html.matchAll(/id="(\w+)"([^>]*)>/g)].map(([,id,attrs])=>
  [id,{value:attrs.match(/value="(-?\d+)"/)?.[1]??''}]));
nodes.data.textContent=html.split('id="data">')[1].split('</script>')[0];
const data=JSON.parse(nodes.data.textContent);
nodes.cap.value='588'; nodes.order.value='1'; nodes.drop.value='0';
const ctx={document:{getElementById:id=>nodes[id]}};
vm.runInNewContext(html.split('<script>')[1].split('</script>')[0],ctx);
function check(elapsed,loss){
  assert.ok(nodes.rows.innerHTML.includes(`<td>${elapsed}</td><td>${loss}</td>`));
}
check(58611,1280);
nodes.cost.onclick();check(58947,1498);check(58349,900);
nodes.gain.onclick();check(59108,1704);check(58186,782);
nodes.transfer.onclick();check(58873,1332);
nodes.fail.onclick();check(57987,750);
assert.match(nodes.summary.textContent,/exceeds/);
nodes.bound.onclick();
for(let d=0;d<4;d++){
  nodes.drop.value=d;nodes.drop.oninput();
  assert.equal(nodes.early.disabled,!!(d&1));
  assert.equal(nodes.late.disabled,!!(d&2));
  assert.ok(nodes.bars.innerHTML.includes(`<b>${[1280,1350,1236,1260][d]}</b>`));
}
let checks=0;
for(const [key,{plans}] of Object.entries(data.profiles)){
  const [cap,mode]=key.split('-');
  for(const order of [0,1])for(const p of [0,73,300,461,609,2015,2017,2111]){
    for(const c of [2,6,17,18,19,64]){
      const dt=(j,t)=>data.warm[j>c?1-order:order][(p+t)%2112];
      let t=data.starts[order][p],early,late;
      for(let j=3;j<=18;j++){
        const duration=dt(j,t);
        if(j===6)early=duration;
        if(j===18)late=duration;
        t+=duration;
      }
      for(const e of [null,-2,-1,0,1,2])for(const f of [null,-2,-1,0,1,2]){
        const d=Number(e===null)+2*Number(f===null);
        const a=e===null?-1:Math.floor((early+e)/16),b=f===null?-1:Math.floor((late+f)/16);
        const x=a<0||mode==='full'?a:+mode[a-55];
        const plan=plans[[x,b]]??plans[[-1,b]]??plans[[x,-1]]??plans[[-1,-1]];
        let end=t;
        for(let j=19;j<=64;j++)end+=dt(j,end)+(plan.includes(j)?2:0);
        const actual=ctx.replay(mode,cap,order,d,p,c,e,f);
        assert.equal(actual.elapsed,end);
        assert.equal(String(actual.plan),String(plan));
        checks++;
      }
    }
  }
}
console.log(checks,'history replays and all presets passed');
