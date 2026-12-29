const fs = require('node:fs'), vm = require('node:vm'), assert = require('node:assert/strict');
const page = fs.readFileSync('selector-dag.html','utf8');
const nodes = Object.fromEntries([...page.matchAll(/ id="(\w+)"/g)].map(m=>[m[1],{}]));
const document = {getElementById: id=>nodes[id]};
const cases = vm.runInNewContext(page.split('<script>')[1].split('</script>')[0]+'\ncases',{document});
assert.equal(cases.length,4);
const times=()=>['a','b','c'].map(id=>nodes[id].textContent);
assert.deepEqual(times(),[550,550,548]);
nodes.medium.onclick();
assert.deepEqual(times(),[548,548,548]);
nodes.small.onclick();
assert.deepEqual(times(),[550,550,548]);
nodes.scenario.value='0';
nodes.scenario.onchange();
nodes.large.onclick();
assert.deepEqual(times(),[190,182,182]);
assert.match(nodes.steps.innerHTML,/still costs one clock/);
for(const [i,c] of cases.entries()){
    nodes.scenario.value=String(i);
    nodes.scenario.onchange();
    for(let cap=2;cap<=56;cap++){
        nodes.budget.value=String(cap);
        nodes.budget.oninput();
        for(const [j,list] of c.plans.entries()){
            nodes.method.value=String(j);
            nodes.method.onchange();
            const best=Math.min(...list.filter(r=>r.bits.length<=cap).map(r=>r.worst));
            const r=list.find(x=>x.worst===best);
            assert.equal(times()[j],best);
            assert.equal(nodes.bits.textContent.replaceAll(' ',''),r.bits);
            for(const [k,[mask,prefix,action,t]] of r.runs.entries()){
                nodes.phase.value=String(k);
                nodes.phase.onchange();
                assert.equal(prefix,mask.slice(1,1+prefix.length));
                assert.equal(nodes.graph.innerHTML.split('class="used"').length-1,prefix.length);
                assert.ok(nodes.outcome.textContent.includes(mask+' · '+t+' '));
                assert.ok(nodes.steps.innerHTML.includes('Select '+action+' '));
            }
        }
    }
}
console.log('Checked 3300 graph views across four cases, 55 budgets, three strategies and five phases');
