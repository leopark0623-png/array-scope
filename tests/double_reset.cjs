// Exercise the offline inspector with a minimal DOM. No layout assumptions.
const assert=require('node:assert/strict');
const fs=require('node:fs'),vm=require('node:vm');
const html=fs.readFileSync('double-reset.html','utf8');
const nodes=Object.fromEntries([...html.matchAll(/\bid="(\w+)"/g)].map(m=>[m[1],{}]));
nodes.clock.value='29';
nodes.records.textContent=html.split('id="records">')[1].split('</script>')[0];
const records=JSON.parse(nodes.records.textContent);
vm.runInNewContext(html.split('<script>')[1].split('</script>')[0],
                   {document:{getElementById:id=>nodes[id]}});
assert.match(nodes.finding.textContent,/64 clocks later/);
nodes.saving.onclick();
assert.match(nodes.finding.textContent,/108 clocks earlier/);
nodes.tie.onclick();
assert.match(nodes.owners.innerHTML,/Cancel 23/);
assert.doesNotMatch(nodes.owners.innerHTML,/Discard 11/);
nodes.next.onclick();
assert.equal(+nodes.clock.value,25);
nodes.prev.onclick();
assert.equal(+nodes.clock.value,24);
let ticks=0;
for(const [mode,list] of Object.entries(records)){
  nodes.mode.value=mode;
  nodes.mode.onchange();
  assert.equal(+nodes.lag.max,list.length);
  list.forEach(({issues,first,all},idx)=>{
    nodes.lag.value=String(idx+1);
    nodes.lag.oninput();
    const cols=[first,all];
    const expected=[0,1].flatMap(i=>cols.map(p=>p.drops[i][1]))
      .concat(['grant','take','commit','quiet'].flatMap(k=>cols.map(p=>p[k])));
    assert.deepEqual([...nodes.rows.innerHTML.matchAll(/<td>(\d+)<\/td>/g)].map(m=>+m[1]),expected);
    const count=[0,0];
    for(let t=0;t<=Math.max(first.quiet,all.quiet);t++){
      nodes.clock.value=String(t);
      nodes.clock.oninput();
      const articles=nodes.owners.innerHTML.split('</article>');
      assert(!/NaN|undefined/.test(nodes.owners.innerHTML));
      cols.forEach((p,i)=>{
        for(const [owner,drop] of p.drops)if(drop===t){
          assert(articles[i].includes('Discard '+owner));
          count[i]--;
        }
        if(p.take===t)count[i]--;
        if(issues.includes(t)||t===p.grant)count[i]++;
        assert(count[i]>=0&&count[i]<=2);
        assert(articles[i].includes(count[i]+'/2 occupied'));
        assert.equal(articles[i].includes('Publish'),p.commit===t);
      });
      ticks++;
    }
    assert.deepEqual(count,[0,0]);
  });
}
nodes.penalty.onclick();
assert.equal(+nodes.lag.value,21);
console.log('Mock DOM checked 131 pairs and',ticks,'clock selections');
