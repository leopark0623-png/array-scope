const fs=require('node:fs'),vm=require('node:vm'),assert=require('node:assert/strict');
const html=fs.readFileSync(process.argv[2]||'fixed-launch.html','utf8');
const nodes=Object.fromEntries([...html.matchAll(/ id="(\w+)"/g)].map(m=>[m[1],{style:{}}]));
const data=vm.runInNewContext(html.split('<script>')[1].split('</script>')[0]+'\ndata',
                              {document:{getElementById:id=>nodes[id]}});
assert.equal(nodes.diff.textContent,'-74');
nodes.loss.onclick();
assert.equal(nodes.diff.textContent,'+74');
assert.equal(nodes.a.textContent,'206');
assert.equal(nodes.b.textContent,'280');
nodes.gain.onclick();
assert.equal(nodes.shifts.textContent,'44 (+3) → 144 (+1)');
assert.equal(data.scenarios.length,80);
assert.equal(data.logs.length,28);
const paths=new Set();
let checked=0;
for(const [j,i,g,ref] of data.scenarios){
    paths.add([j,i,g].join());
    nodes.lat.value=String(j);
    nodes.ready.value=String(i);
    nodes.gap.value=g;
    nodes.gap.onchange();
    const ready=t=>'10001'[(i+t)%5];
    const samples=ready(1)==='0'?'0':'1'+ready(2+Number(g[0]));
    for(const [index,{left,right,cuts}] of data.logs[ref].entries()){
        nodes.trial.value=String(index);
        nodes.trial.onchange();
        assert.equal(nodes.bits.textContent,samples);
        assert.equal(nodes.start.textContent,'2 → '+(samples==='0'?4:5+Number(g[0])));
        assert.equal(Number(nodes.diff.textContent),right.end-left.end);
        assert.equal(nodes.cmd.textContent.split('--replay ')[1],
                     [j,i,g,['gain','loss','fixed','adaptive'][index]].join(' '));
        for(const trace of [left,right]){
            assert.equal(trace.log.length,20);
            for(const [grant,accept] of trace.log){
                const offset=cuts.reduce((x,[t,s])=>t<=grant?x+s:x,j);
                let t=grant+[7,1,2,9][(grant+offset)%4];
                while(ready(t)==='0') t++;
                assert.equal(t,accept);
            }
        }
        for(let k=0;k<20;k++){
            nodes.cursor.value=String(k+1);
            nodes.cursor.oninput();
            const [a,b]=left.log[k],[c,d]=right.log[k];
            const cells=[k+1,a,b,c,d,d-b].map(v=>'<td>'+v+'</td>').join('');
            assert.ok(nodes.trace.innerHTML.includes('<tr class="on">'+cells+'</tr>'));
            checked++;
        }
    }
}
assert.equal(paths.size,80);
assert.equal(checked,6400);
console.log('Mock DOM verified',checked,'paired packet selections');
