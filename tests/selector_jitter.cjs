const fs = require('node:fs'), vm = require('node:vm'), assert = require('node:assert/strict');
const html=fs.readFileSync(process.argv[2]||'selector-jitter.html','utf8');
const nodes=Object.fromEntries([...html.matchAll(/ id="(\w+)"/g)].map(m=>[m[1],{}]));
const script=html.split('<script>')[1].split('</script>')[0];
const cases=vm.runInNewContext(script+'\ncases',{document:{getElementById:id=>nodes[id]}});
assert.equal(cases.length,120);
assert.equal(nodes.scenario.value,'11');
assert.match(nodes.note.textContent,/4/);
nodes.trade.onclick();
assert.match(nodes.summary.textContent,/620.*608.*2.*12/);
nodes.size.onclick();
assert.match(nodes.summary.textContent,/155.*155.*4.*2/);
nodes.miss.onclick();
assert.match(nodes.cards.innerHTML,/216.*C/);
let late=0,views=0,reads=0;
for (const [n,c] of cases.entries()){
    nodes.scenario.value=String(n);
    nodes.scenario.onchange();
    for (const [i,s] of c.streams.entries()){
        nodes.phase.value=String(i);
        nodes.phase.onchange();
        assert.equal(s,[1,2,3,4,5].map(t=>c.mask[(t+i)%c.mask.length]).join(''));
        for (const [j,g] of ['00','11','01','10'].entries()){
            nodes.gaps.value=g;
            nodes.gaps.onchange();
            views++;
            assert.equal(nodes.results.innerHTML.split('class="selected"').length,2);
            const row=nodes.results.innerHTML.split('class="selected">')[1].split('</tr>')[0];
            assert.ok(row.includes(g[0]+', '+g[1]));
            for(const [k,p] of c.plans.entries()){
                const [,h,a,t]=p.runs[j*c.mask.length+i].match(/^([01]*)([RC])(\d+)$/);
                const samples={'00':[1,2,3],'01':[1,2,4],'10':[1,3,4],'11':[1,3,5]}[g].slice(0,h.length);
                assert.equal(h,samples.map(x=>s[x-1]).join(''));
                const line=nodes.timeline.innerHTML.split('<tr>')[3+k].split('</tr>')[0];
                const cells=[...line.matchAll(/<span [^>]+>(.)<\/span>/g)].map(m=>m[1]);
                const end=samples.at(-1)||0;
                assert.deepEqual(cells,Array.from(s.slice(0,end),(b,x)=>samples.includes(x+1)?b:'W')
                                 .concat(Array(p.delay).fill('D'),'L'));
                assert.ok(row.split('<td>')[k+1].includes(t+' · '+(h||'—')+' → '+a));
                if(+t>p.bound){
                    assert.deepEqual([n,i,g,k,+t],[11,0,'10',0,216]);
                    late++;
                }
                reads+=h.length;
            }
        }
    }
}
assert.equal(views,1920);
assert.equal(late,1);
console.log({views,reads,late});
