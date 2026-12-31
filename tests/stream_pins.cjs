const assert=require('node:assert/strict');
const html=require('node:fs').readFileSync('stream-pins.html','utf8');
const nodes={};
for(const [,id] of html.matchAll(/ id="(\w+)"/g)){
    assert(!nodes[id]);
    nodes[id]={};
}
for(const id of ['traces','mutation'])
    nodes[id].textContent=html.split('id="'+id+'">')[1].split('</script>')[0];
const runs=JSON.parse(nodes.traces.textContent);
const fault=JSON.parse(nodes.mutation.textContent);
require('node:vm').runInNewContext(html.split('<script>')[1].split('</script>')[0],{
    document:{getElementById:id=>nodes[id]}
});
assert.equal(+nodes.tick.value,46);
assert.equal((nodes.grid.innerHTML.match(/class="bad"/g)||[]).length,3);
assert.match(nodes.coverage.textContent,/91 .*59 .*32/);
nodes.jump.onclick();
assert.equal(+nodes.tick.value,89);
assert.match(nodes.explain.textContent,/last stale/);
nodes.prev.onclick();
assert.match(nodes.grid.innerHTML,/class="bad"/);
nodes.overlap.onclick();
assert.match(nodes.bus.textContent,/HELD .*807f .*Advance tile 0/);
nodes.next.onclick();
assert.match(nodes.bus.textContent,/HELD .*807f .*No advance/);
let total=0,divergent=0;
runs.forEach((run,n)=>{
    nodes.run.value=String(n);
    nodes.run.onchange();
    assert.equal(nodes.jump.disabled,n!==1);
    assert.equal(+nodes.tick.max,run.rows.length-1);
    ['time','blocked','advanced','adds'].forEach((id,j)=>
        assert.equal(nodes[id].textContent,run.metrics[j]));
    run.rows.forEach((r,i)=>{
        nodes.tick.value=String(i);
        nodes.tick.oninput();
        total++;
        assert.equal(nodes.prev.disabled,i===0);
        assert.equal(nodes.next.disabled,i===run.rows.length-1);
        assert(nodes.at.textContent.startsWith('Clock '+i+' / '));
        assert(nodes.at.textContent.endsWith(r[0]+' · Gen '+r[9]));
        const mismatch=n===1 && r.slice(11).some((p,z)=>p.slice(0,2).join()!=fault.witness[i][z].join());
        assert.equal(nodes.explain.className==='warn',mismatch);
        if(mismatch)divergent++;
        for(const id of ['wait','move','diff']){
            const track=nodes[id].innerHTML.split('<i class="').slice(1);
            assert.equal(track.length,run.rows.length);
            assert(track[i].includes('sel'));
        }
        const rows=nodes.grid.innerHTML.split('<tr>').slice(1);
        assert.equal(rows.length,4);
        rows.forEach((row,z)=>{
            const values=[...row.matchAll(/<td[^>]*>(.*?)<\/td>/g)].map(m=>m[1]);
            const [l,b,en,sum,count]=r[11+z];
            assert.deepEqual(values.slice(1),[l+', '+b,n===1?fault.witness[i][z].join(', '):'—',
                en?'On':'Off',String(count),String(sum)]);
        });
    });
});
assert.equal(divergent,43);
nodes.fault.onclick();
assert.equal(+nodes.tick.value,46);
console.log(total+' positions, 43 divergent clocks, navigation and four PE rows passed');
