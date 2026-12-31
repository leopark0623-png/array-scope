// Execute the actual atlas controls and compare every distinct suffix state.
const assert=require('node:assert/strict'), fs=require('node:fs'), vm=require('node:vm');
const html=fs.readFileSync('launch-window.html','utf8');
const nodes=Object.fromEntries([...html.matchAll(/id="(\w+)"([^>]*)>/g)].map(([,id,attrs])=>
  [id,{value:attrs.match(/value="(-?\d+)"/)?.[1]??'',setAttribute(k,v){this[k]=v;}}]));
nodes.data.textContent=html.split('id="data">')[1].split('</script>')[0];
const ctx={document:{getElementById:id=>nodes[id]},Map,Math,Number};
vm.runInNewContext(html.split('<script>')[1].split('</script>')[0],ctx);
const d=JSON.parse(nodes.data.textContent);
assert.match(nodes.summary.textContent,/982 clocks earlier/);
nodes.alias.onclick();
assert.match(nodes.state.textContent,/Same job 3 state/);
nodes.near.onclick();
assert.match(nodes.state.textContent,/Outside/);
assert.match(nodes.rows.innerHTML,/>1280</);
nodes.worst.onclick();
assert.match(nodes.rows.innerHTML,/>1704</);
nodes.missing.onclick();
assert.match(nodes.summary.textContent,/Unseen bin/);
nodes.map.getBoundingClientRect=()=>({left:100,top:20,width:640,height:330});
for(const [x,y,p] of [[739,349,2111],[100,20,0],[740,20,0]]){
  nodes.map.onclick({clientX:x,clientY:y});
  assert.equal(+nodes.phase.value,p);
}
nodes.early.onclick();
nodes.oldPeak.onclick();
assert.equal(+nodes.cut.value,15);
nodes.newPeak.onclick();
assert.match(nodes.rows.innerHTML,/>572</);
const weights=new Map(),outcomes=[0,0,0];
for(let p=0;p<2112;p++){
  const q=(p+d.starts[p])%2112;
  weights.set(q,1+(weights.get(q)||0));
  const [a,b]=d.classes[q].peaks;
  outcomes[1+Math.sign(b-a)]++;
}
assert.deepEqual(outcomes,[1462,235,415]);
assert.equal(weights.size,228);
let checked=0,unseen=0;
for(const [q,n] of weights){
  const row=d.classes[q];
  assert.equal(row.count,n);
  const peaks=[-1,-1,-1],misses=[0,0],witness=[];
  for(let c=2;c<=64;c++){
    const best=ctx.optimum(q,c);
    for(let i=0;i<3;i++){
      for(let e=i===2?0:-2;e<=(i===2?0:2);e++){
        const r=ctx.simulate(q,c,e,i);
        if(r.missing)misses[i]++;
        assert.ok(r.elapsed>=best);
        if(r.elapsed-best>peaks[i]){
          peaks[i]=r.elapsed-best;
          witness[i]=[c,e];
        }
      }
    }
    checked+=n*5;
  }
  assert.deepEqual(peaks,row.peaks.slice(0,3));
  assert.deepEqual(witness,row.witness.slice(0,3));
  assert.deepEqual(misses,row.misses);
  assert.deepEqual(d.shared.common,d.shared.fallback);
  assert.equal(row.peaks[3],peaks[2]);
  unseen+=n*misses[1];
}
assert.equal(checked,665280);
assert.equal(unseen,1064);
console.log('Forward search matched 228 × 63 optima and peak witnesses across',checked,'weighted cases per controller');
