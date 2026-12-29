const fs=require('node:fs'),vm=require('node:vm'),assert=require('node:assert/strict');
const html=fs.readFileSync(process.argv[2]||'launch-risk.html','utf8');
const nodes=Object.fromEntries([...html.matchAll(/ id="(\w+)"/g)].map(m=>[m[1],{}]));
const data=vm.runInNewContext(html.split('<script>')[1].split('</script>')[0]+'\ndata',
                              {document:{getElementById:id=>nodes[id]}});
assert.equal(nodes.times.textContent,'106 → 158');
assert.equal(nodes.diff.textContent,'+52');
assert.equal(nodes.policy.textContent,'5 / 2');
nodes.which.value='0';
nodes.which.onchange();
assert.equal(nodes.times.textContent,'142 → 172');
assert.equal(data.length,3);
let selections=0,packets=0;
for(const [index,model] of data.entries()){
    nodes.job.value=String(index);
    nodes.job.onchange();
    assert.equal(model.scores.length,78);
    const thresholds=[52,74,60],best=[170,290,514];
    assert.equal(Number(nodes.limit.textContent),thresholds[index]);
    nodes.below.onclick();
    assert.equal(nodes.policy.textContent,'0 / 1');
    nodes.at.onclick();
    assert.equal(Number(nodes.loss.textContent),thresholds[index]);
    nodes.fast.onclick();
    assert.equal(Number(nodes.peak.textContent),best[index]);
    assert.ok(model.scores.every(r=>r[1]<=100));
    for(let cap=0;cap<=100;cap++){
        const rows=model.scores.filter(r=>r[1]<=cap);
        const [peak,loss,mask,delay]=rows.sort((a,b)=>a[0]-b[0]||a[1]-b[1]||a[2]-b[2]||a[3]-b[3])[0];
        nodes.cap.value=String(cap);
        nodes.cap.oninput();
        assert.equal(nodes.policy.textContent,mask+' / '+delay);
        assert.equal(nodes.count.textContent,rows.length+' / 78');
        assert.equal(Number(nodes.peak.textContent),peak);
        assert.equal(Number(nodes.loss.textContent),loss);
        assert.ok(!nodes.plot.innerHTML.includes('NaN'));
        assert.ok(nodes.cmd.textContent.endsWith(' '+cap));
        for(const w of [0,1]){
            nodes.which.value=String(w);
            nodes.which.onchange();
            const trial=model.demos.find(x=>x.rule[2]===mask&&x.rule[3]===delay).cases[w];
            assert.equal(nodes.times.textContent,trial.ends.join(' → '));
            assert.equal(w?Number(nodes.diff.textContent):trial.ends[1],w?loss:peak);
            selections++;
        }
    }
    for(const item of model.demos){
        nodes.cap.value=String(item.rule[1]);
        nodes.cap.oninput();
        for(const [w,trial] of item.cases.entries()){
            nodes.which.value=String(w);
            nodes.which.onchange();
            for(const [index,[a,b]] of trial.logs[0].entries()){
                nodes.packet.value=String(index+1);
                nodes.packet.oninput();
                const [c,d]=trial.logs[1][index];
                const cells=[index+1,a,b,c,d,d-b].map(v=>'<td>'+v+'</td>').join('');
                assert.ok(nodes.rows.innerHTML.includes('<tr class="hit">'+cells+'</tr>'));
                packets++;
            }
        }
    }
}
console.log('Mock DOM checked',selections,'budget and witness selections,',packets,'packet rows');

for(let j=0;j<3;j++){
    nodes.job.value=String(j);
    nodes.job.onchange();
    for(let c=0;c<=100;c++){
        nodes.cap.value=String(c);
        nodes.cap.oninput();
        const values=[...nodes.comparison.innerHTML.matchAll(/<td>(\d+)<\/td>/g)].map(m=>+m[1]);
        const start=[52,74,60][j], shared=[54,76,80][j];
        const slow=[176,292,520][j], fast=[172,290,518][j];
        const reuse=c<start || (j===0 && c>=54) ? [fast,0] : [[178,60],[296,76],[524,82]][j];
        assert.deepEqual(values,[...reuse,...(c<shared?[slow,0]:[fast,shared]),
                                 ...(c<start?[slow,0]:[fast,start])]);
        assert.equal(nodes.verdict.textContent.includes('(+'),reuse[1]>c);
        assert.ok(nodes.phasecmd.textContent.endsWith(' '+c+' --check'));
        if(j===2 && c===60) assert.equal(nodes.example.textContent,'430 → 512 · Δ 82');
    }
}

const ko=html.includes('lang="ko"');
for(let j=0;j<3;j++){
    nodes.job.value=String(j);
    nodes.job.onchange();
    for(let c=0;c<=100;c++){
        nodes.cap.value=String(c);
        nodes.cap.oninput();
        const threshold=[52,74,60][j];
        const cost=['172 / 52','290 / 74',c<80?'520 / 60':'518 / 80'][j];
        assert.equal(nodes.regCost.textContent,c<threshold?'—':cost);
        const win=c>=threshold&&j!==2;
        assert.equal(nodes.pick.textContent,ko?(win?'등록형':'공용'):(win?'Registered':'Shared'));
    }
}
const runs=JSON.parse(html.split('const exampleRuns=')[1].split(';')[0]);
for(let n=0;n<39;n++){
    nodes.event.value=String(n+1);
    nodes.event.oninput();
    assert.equal(nodes.eventNum.textContent,(n+1)+' / 39');
    assert.equal((nodes.race.innerHTML.match(/<circle/g)||[]).length,4);
    assert.ok(!/NaN|undefined/.test(nodes.race.innerHTML));
    for(const [i,row] of runs.entries()){
        assert.equal(row.end,[424,470,506,470][i]);
        const cells=[row.bits||'—',row.first,...row.packets[n],row.end,row.end-424];
        assert.ok(nodes.events.innerHTML.includes(cells.map(v=>'<td>'+v+'</td>').join('')));
    }
}
