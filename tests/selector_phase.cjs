const fs = require('node:fs'), vm = require('node:vm'), assert = require('node:assert/strict');
const page=fs.readFileSync(process.argv[2]||'selector-phase.html','utf8');
const nodes=Object.fromEntries([...page.matchAll(/ id="(\w+)"/g)].map(m=>[m[1],{}]));
const cases=vm.runInNewContext(page.split('<script>')[1].split('</script>')[0]+'\ncases',
                               {document:{getElementById:id=>nodes[id]}});
assert.equal(cases.length,24);
assert.match(nodes.cards.innerHTML,/652.*628.*628/);
assert.match(nodes.delta.textContent,/45 → 53.*41 → 48/);
assert.match(nodes.trace.innerHTML,/652.*592.*592/);
nodes.loss.onclick();
assert.match(nodes.cards.innerHTML,/412.*404.*396/);
nodes.bits.onclick();
assert.equal(nodes.cap.textContent,'4');
assert.match(nodes.chart.innerHTML,/314/);
nodes.repair.onclick();
assert.equal(nodes.rotation.value,'3');
let rows=0,budgets=0;
for(const [n,c] of cases.entries()){
    nodes.scenario.value=String(n);
    nodes.scenario.onchange();
    for(const [j,r] of c.rows.entries()){
        rows++;
        nodes.rotation.value=String(j);
        nodes.rotation.onchange();
        const chosen=nodes.results.innerHTML.split('class="chosen"');
        assert.equal(chosen.length,2);
        assert.ok(chosen[1].startsWith('><th>'+j+' · '+c.latency.slice(j).concat(c.latency.slice(0,j)).join(', ')));
        assert.ok(nodes.input.textContent.includes(c.mask.slice(r.phase)+c.mask.slice(0,r.phase)));
        assert.ok(nodes.input.textContent.includes(r.gaps.split('').join(', ')));
        assert.equal(r.witness[0][0],r.maxima[0]);
        for(const [i,[time,action]] of r.witness.entries()){
            const line=nodes.trace.innerHTML.split('<tr')[i+2].split('</tr>')[0];
            assert.ok(line.includes('<td>'+action+'</td><td>'+time+'</td>'));
            assert.ok(time<=r.maxima[i] && r.maxima[i]<=c.bounds[i]);
        }
        if(r.diff){
            const [,a,b,x,y]=r.diff;
            assert.ok(nodes.delta.textContent.includes(a+' → '+b));
            assert.ok(nodes.delta.textContent.includes(x+' → '+y));
        }else assert.ok(!nodes.delta.textContent.includes('→'));
    }
    let [a,b]=[Infinity,Infinity];
    for(let cap=2;cap<=56;cap++){
        budgets++;
        nodes.budget.value=String(cap);
        nodes.budget.oninput();
        const pair=c.curve.find(x=>x[0]===cap);
        if(pair){
            assert.ok(pair[1]<=a && pair[2]<=b && pair[1]>=pair[2]);
            [,a,b]=pair;
        }
        const html=nodes.chart.innerHTML;
        assert.equal(nodes.cap.textContent,String(cap));
        assert.ok(html.includes('· '+a+'</strong>') && html.includes('· '+b+'</strong>'));
        assert.ok(!/NaN|undefined|Infinity/.test(html));
    }
    assert.equal(a,c.bounds[1]);
    assert.equal(b,c.bounds[2]);
}
assert.equal(rows,90);
assert.equal(budgets,1320);
console.log({rows,budgets});
