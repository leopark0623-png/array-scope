const fs = require('node:fs'), vm = require('node:vm'), assert = require('node:assert/strict');
const page = fs.readFileSync(process.argv[2] || 'selector-rom.html','utf8');
const nodes = Object.fromEntries([...page.matchAll(/ id="(\w+)"/g)].map(m=>[m[1],{}]));
const document = {getElementById: id => nodes[id]};
const cases = vm.runInNewContext(page.split('<script>')[1].split('</script>')[0]+'\ncases', {document});
assert.equal(cases.length,13);
assert.equal(nodes.split.textContent,190);
assert.equal(nodes.dense.textContent,182);
nodes.plus.onclick();
assert.equal(nodes.split.textContent,182);
nodes.minus.onclick();
assert.equal(nodes.split.textContent,190);
for(const [i,c] of cases.entries()){
    nodes.scenario.value=i;
    nodes.scenario.onchange();
    for(let bits=2;bits<=120;bits++){
        nodes.budget.value=bits;
        nodes.budget.oninput();
        const best = ['split','dense'].map(id=>{
            const width = n=>id==='dense'?Math.ceil(Math.log2(n+2)):2+Math.ceil(Math.log2(n));
            const allowed = c.best.filter((_,j)=>(2*j+1)*width(j+1)<=bits);
            const time = Math.min(...allowed);
            assert.equal(nodes[id].textContent,time);
            assert.equal(nodes[id+'Bits'].textContent,(2*c.best.indexOf(time)+1)*width(c.best.indexOf(time)+1));
            return time;
        });
        assert.equal(nodes.fast.textContent,Math.min(c.direct,...best));
        assert.equal(nodes.direct.textContent,c.direct);
    }
}
console.log('13 scenarios × 119 budgets, both encodings and bypass OK');
