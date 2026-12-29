const fs = require('node:fs'), vm = require('node:vm'), assert = require('node:assert/strict');
const page=fs.readFileSync(process.argv[2]||'latency-step.html','utf8');
const nodes=Object.fromEntries([...page.matchAll(/ id="(\w+)"/g)].map(m=>[m[1],{}]));
const cases=vm.runInNewContext(page.split('<script>')[1].split('</script>')[0]+'\ncases',
                              {document:{getElementById:id=>nodes[id]}});
assert.equal(cases.length,20);
assert.equal(nodes.end.textContent,'658');
assert.match(nodes.trace.innerHTML,/59.*61.*64.*59.*66.*69/);
nodes.next.onclick();
assert.equal(nodes.end.textContent,'598');
nodes.back.onclick();
assert.equal(nodes.end.textContent,'658');
nodes.after.onclick();
assert.equal(nodes.change.textContent,'-30');
nodes.tail.onclick();
assert.ok(nodes.next.disabled);
assert.equal(nodes.trace.innerHTML,'');
nodes.edge.onclick();
let clocks=0,over=0;
for(const c of cases){
    nodes.latency.value=String(c.j);
    nodes.latency.onchange();
    nodes.ready.value=String(c.i);
    nodes.ready.onchange();
    for(const [s,row] of c.rows.entries()){
        nodes.shift.value=String(s+1);
        nodes.shift.onchange();
        let t=0;
        for(const [n,[end,diff,accepted]] of row.entries()){
            const stop=n===c.log.length?c.base:c.log[n][0];
            if(diff!==undefined){
                assert.ok(diff>=n);
                const [issue,old]=c.log[diff];
                let due=issue+[7,1,2,9][(issue+c.j+s+1)%4];
                while('10001'[(due+c.i)%5]==='0')due++;
                assert.equal(due,accepted);
                assert.notEqual(old,due);
            }
            for(;t<=stop;t++){
                nodes.cut.value=String(t);
                nodes.cut.oninput();
                assert.equal(nodes.end.textContent,String(end));
                assert.equal(nodes.trace.innerHTML==='',diff===undefined);
                assert.equal(nodes.cmd.textContent,`python3 examples/latency_step.py --replay ${c.j} ${c.i} ${s+1} ${t}`);
                assert.ok(!/NaN|undefined|Infinity/.test(nodes.plot.innerHTML));
                assert.equal(nodes.back.disabled,t===0);
                clocks++;
                over+=end>628;
            }
        }
        assert.ok(nodes.next.disabled);
    }
}
assert.equal(clocks,35928);
assert.equal(over,3146);
console.log({clocks,over});
