const fs = require('node:fs'), vm = require('node:vm'), assert = require('node:assert/strict');
const page = fs.readFileSync(process.argv[2]||'selector-lookup.html','utf8');
const nodes = Object.fromEntries([...page.matchAll(/ id="(\w+)"/g)].map(m=>[m[1],{}]));
const document = {getElementById: id=>nodes[id]??= {}};
const context = {document};
const cases = vm.runInNewContext(page.split('<script>')[1].split('</script>')[0]+'\ncases',context);
assert.equal(cases.length,120);
assert.equal(nodes.scenario.value,6);
assert.equal(nodes.phase.value,4);
assert.ok(nodes.summary.textContent.includes('101'));
assert.ok(nodes.summary.textContent.includes('148'));
nodes.demo1.onclick();
assert.ok(nodes.tradeoff.textContent.includes('608'));
assert.ok(nodes.tradeoff.textContent.includes('620'));
nodes.demo2.onclick();
assert.ok(nodes.results.innerHTML.includes('338'));
assert.ok(nodes.results.innerHTML.includes('314'));
nodes.demo3.onclick();
assert.equal(nodes.scenario.value,0);
nodes.demo0.onclick();
let phases=0, rejects=0;
for(const [i,c] of cases.entries()){
    nodes.scenario.value=String(i);
    nodes.scenario.onchange();
    assert.equal(c.plans[0].bits,c.plans[1].bits);
    assert.equal(c.plans[3].bits,c.plans[4].bits);
    assert.ok(!nodes.setup.textContent.includes('undefined'));
    for(const [j,s] of c.streams.entries()){
        nodes.phase.value=String(j);
        nodes.phase.onchange();
        phases++;
        assert.equal(s,[1,2,3,4,5].map(t=>c.mask[(j+t)%c.mask.length]).join(''));
        const [a,b]=c.plans.map(r=>r.runs[j][0].length);
        assert.equal(nodes.timeline.innerHTML.split('class="read"').length-1,a+b);
        assert.equal(nodes.timeline.innerHTML.split('class="wait"').length-1,Math.max(0,b-1));
        for(const [k,plan] of c.plans.entries()){
            const [prefix,action,t]=plan.runs[j];
            const expected=Array.from(s).filter((_,x)=>x%(1+plan.gap)===0).join('');
            assert.ok(expected.startsWith(prefix));
            assert.equal(action==='!',t===null);
            if(t===null){assert.equal(k,1);rejects++}
            const row=nodes.results.innerHTML.split('<tr>')[k+1];
            assert.ok(row.includes('<td>'+action+'</td>'));
            if(t!==null)assert.ok(row.includes('<td>'+t+'</td>'));
            if(k===0 && prefix)assert.ok(nodes.rules.textContent.includes(prefix+' → '+action));
        }
    }
}
assert.equal(phases,480);
assert.equal(rejects,24);
console.log('480 phase views, 2400 outcomes, 24 rejections and four presets OK');
