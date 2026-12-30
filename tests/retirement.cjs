// Exercise the offline timeline logic with a small DOM substitute.
const assert=require('node:assert/strict');
const fs=require('node:fs');
const vm=require('node:vm');
const html=fs.readFileSync('retirement.html','utf8');
const nodes=Object.fromEntries([...html.matchAll(/\bid="([\w-]+)"/g)].map(m=>[m[1],{}]));
nodes.records.textContent=html.split('id="records">')[1].split('</script>')[0];
const records=JSON.parse(nodes.records.textContent);
nodes.lag.value='14';
nodes.mask.value='sparse';
nodes.policy.value='tagged';
nodes.clock.value='24';
vm.runInNewContext(html.split('<script>')[1].split('</script>')[0],
                   {document:{getElementById:id=>nodes[id]}});
assert.equal(nodes.finding.textContent,'Commit 64 clocks earlier · Port quiet 3 clocks earlier');
assert(nodes.events.innerHTML.includes('Discard old reply'));
assert(nodes.events.innerHTML.includes('Accept live reply'));
let inspected=0;
for(const [bits,data] of Object.entries(records)){
  nodes.mask.value=bits.length===64?'sparse':bits;
  nodes.mask.onchange();
  for(const policy of ['drain','tagged']){
    nodes.policy.value=policy;
    nodes.policy.onchange();
    for(let n=2;n<=64;n++){
      const pair=data.slice(n-2,n).map(p=>p[policy]);
      nodes.lag.value=n;
      nodes.lag.oninput();
      const expected=['issue','reset','first','live','drop','commit','quiet'].flatMap(k=>pair.map(p=>p[k]));
      expected.push(...pair.map(p=>p.quiet-p.commit));
      assert.deepEqual([...nodes.rows.innerHTML.matchAll(/<td>(\d+)<\/td>/g)].map(m=>+m[1]),expected);
      const end=Math.max(...pair.map(p=>p.quiet));
      assert.equal(+nodes.clock.max,end);
      assert(!/undefined|NaN/.test(nodes.bars.innerHTML));
      for(let t=0;t<=end;t++){
        nodes.clock.value=t;
        nodes.clock.oninput();
        assert.equal(nodes.tick.textContent,t+' · READY '+bits[t%bits.length]);
        const descriptions=nodes.events.innerHTML.split('</div>');
        pair.forEach((p,i)=>{
          const text=descriptions[i];
          assert.equal(text.includes('Port quiet')||text.includes('port quiet'),t>=p.quiet);
          assert.equal(text.includes('Discard old reply'),t===p.drop);
          assert.equal(text.includes('Accept live reply'),t===p.live);
          assert.equal(text.includes('Result visible'),t>p.commit);
          assert.equal(text.includes('Old reply held'),t>p.commit&&t<p.drop&&t>=p.issue+n-1+i);
        });
        inspected++;
      }
    }
  }
}
nodes.idle.onclick();
assert(nodes.events.innerHTML.includes('Old reply held'));
nodes.boundary.onclick();
assert(nodes.events.innerHTML.includes('Discard old reply · Publish result · Port quiet'));
nodes.tie.onclick();
assert.equal(nodes.tick.textContent,'24 · READY 1');
console.log('Mock DOM checked 630 adjacent comparisons and',inspected,'clock selections');
