const fs=require('node:fs'), vm=require('node:vm'), assert=require('node:assert/strict');
const html=fs.readFileSync(process.argv[2]||'latency-pair.html','utf8');
const nodes=Object.fromEntries([...html.matchAll(/ id="(\w+)"/g)].map(m=>[m[1],{
    setAttribute(key,value){this[key]=value;}
}]));
const cases=vm.runInNewContext(html.split('<script>')[1].split('</script>')[0]+'\ncases',
                              {document:{getElementById:id=>nodes[id]}});
assert.equal(cases.length,40);
assert.match(nodes.bounds.innerHTML,/628.*658.*676.*644.*662.*674/);
assert.equal(nodes.end.textContent,'676');
assert.match(nodes.pos.textContent,/54 \/ 58/);
assert.match(nodes.trace.innerHTML,/605<\/td><td>614<\/td><td>614/);
for(const [index,id] of ['early','edge','late'].entries()){
    nodes[id].onclick();
    assert.equal(nodes[id]['aria-pressed'],'true');
    assert.equal(nodes.end.textContent,index===1?'676':'658');
    assert.ok(nodes.steps.textContent.includes(String(604+index)));
}
nodes.row.onclick();
assert.equal(nodes.end.textContent,'674');
assert.equal(nodes.nearby.hidden,true);
nodes.col.onclick();
assert.equal(nodes.nearby.hidden,false);
let count=0;
for(const [index,c] of cases.entries()){
    nodes.scenario.value=String(index);
    nodes.scenario.onchange();
    for(const [b,run] of c.runs.entries()){
        nodes.budget.value=String(b);
        nodes.budget.onchange();
        assert.equal(nodes.end.textContent,String(run.end));
        assert.equal(nodes.cmd.textContent.split('--replay ')[1],[c.job,c.j,c.i,b].join(' '));
        assert.ok(run.cuts.length<=b);
        assert.equal(run.log.length,c.job==='row'?63:58);
        for(const [n,[g,a]] of run.log.entries()){
            nodes.cursor.value=String(n+1);
            nodes.cursor.oninput();
            const s=run.cuts.filter(x=>x[0]<=g).reduce((sum,x)=>sum+x[1],0);
            const due=g+[7,1,2,9][(g+c.j+s)%4];
            let t=due;
            while('10001'[(t+c.i)%5]==='0') t++;
            assert.equal(a,t);
            const cells=[n+1,g,due,a,a-due].map(x=>'<td>'+x+'</td>').join('');
            assert.ok(nodes.trace.innerHTML.includes('<tr class="active">'+cells+'</tr>'));
            count++;
        }
    }
}
assert.equal(count,7260);
console.log('Mock DOM checked',count,'packet selections');
