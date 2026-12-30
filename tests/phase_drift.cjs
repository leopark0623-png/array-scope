// Exercise the offline page and compare every selectable change clock.
const assert=require('node:assert/strict'),vm=require('node:vm');
const {execFileSync}=require('node:child_process');
const html=require('node:fs').readFileSync('phase-drift.html','utf8');
const ui=Object.fromEntries([...html.matchAll(/\bid="(\w+)"/g)].map(m=>[m[1],{
  setAttribute(key,value){this[key]=value}
}]));
const {simulate,presets,trials,hintPairs}=vm.runInNewContext(html.split('<script>')[1].split('</script>')[0]+
  '\n;({simulate,presets,trials,hintPairs})',{document:{getElementById:id=>ui[id]}});
assert.match(ui.summary.textContent,/162 clocks earlier/);
assert.match(ui.reason.textContent,/Conflict at 204/);
ui.lag.value=1;ui.lag.onchange();
assert.match(ui.summary.textContent,/120 clocks earlier/);
ui.blind.onclick();
assert.match(ui.reason.textContent,/No conflicting transfer.*wins by 8/);
assert.match(ui.twin.textContent,/identical.*649.*531/);
ui.twice.onclick();
assert.match(ui.detail.innerHTML,/443, 444/);
ui.hold.onclick();
assert.match(ui.explain.textContent,/63 clocks of service \+ 1 held.*after issue/);
ui.sensor.value='valid';ui.sensor.onchange();
assert.match(ui.explain.textContent,/proves slow/);
ui.cut.value=76;ui.cut.oninput();
assert.doesNotMatch(ui.explain.textContent,/after issue/);
for(const key of Object.keys(presets)){
  ui[key].onclick();
  for(let j=1;j<=15;j++){
    ui.pick.value=j;ui.pick.oninput();
    assert.equal(ui.number.textContent,j);
    assert.equal(ui.chart.innerHTML.match(/focus/g).length,3);
  }
}
ui.hidden.onclick();
assert.match(ui.evidence.textContent,/No policy.*394 .*419 \/ 418.*419 \/ 419/);
ui.sensor.value='valid';ui.sensor.onchange();
assert.match(ui.evidence.textContent,/distinguishes the two runs under First[.]/);
ui.risk.onclick();
assert.match(ui.prices.innerHTML,/571.*523.*155 \/ 155/);
assert.match(ui.evidence.textContent,/First \/ Second/);
for(let q=0;q<=100;q++){
  ui.chance.value=q;ui.chance.oninput();
  assert.equal(ui.decision.textContent,'Lowest mean at '+q+'% · '+(q<=83?'Never':'First')+
    ' · '+Math.min(531,571-0.48*q).toFixed(2)+' clocks');
  assert.doesNotMatch(ui.plot.innerHTML,/NaN|Infinity/);
}
ui.late.onclick();
assert.match(ui.decision.textContent,/Second .*489.00/);
ui.chance.value=50;ui.chance.oninput();
assert.match(ui.decision.textContent,/Never .*495.00/);
ui.cut.value=500;ui.cut.oninput();
assert.match(ui.decision.textContent,/Never/);
assert.match(ui.verdict.textContent,/80 clocks earlier/);
assert.match(ui.known.textContent,/394 .*13 prior grants .*345 → 369/);
const same=ui.known.textContent;
ui.afterWait.onclick();
assert.equal(ui.known.textContent,same);
assert.match(ui.verdict.textContent,/80 clocks later/);
ui.atWait.onclick();
assert.match(ui.comparePolicy.innerHTML,/531.*451/);
ui.trial.value=1;ui.trial.onchange();
assert.match(ui.verdict.textContent,/42 clocks earlier/);
ui.fixedBank.onclick();
assert.match(ui.verdict.textContent,/38 clocks later/);
ui.trial.value=2;ui.trial.onchange();
assert.match(ui.known.textContent,/chooses to wait/);
ui.delayPolicy.value=0;ui.delayPolicy.onchange();
assert.match(ui.verdict.textContent,/44 clocks later/);
ui.trial.value=3;ui.trial.onchange();
ui.delayPolicy.value=1;ui.delayPolicy.onchange();
assert.match(ui.known.textContent,/No predicted wait/);
assert.match(ui.hintWhy.textContent,/435 .*allows/);
assert.match(ui.twins.innerHTML,/529.*489.*489.*40.*489.*525.*525.*-36/);
ui.pairHint.value=1;ui.pairHint.onchange();
assert.match(ui.hintWhy.textContent,/331 .*vetoes/);
assert.match(ui.twins.innerHTML,/529.*489.*529.*489.*529.*489/);
for(const lag of [0,1]){
  ui.hintLag.value=lag;ui.hintLag.onchange();
  for(let q=0;q<=100;q++){
    ui.errorRate.value=q;ui.errorRate.oninput();
    const winner=q<=(lag?43:34)?'Adaptive':q<=(lag?85:81)?'Guarded':'Wait';
    assert.ok(ui.hintBest.textContent.split(' leads')[0].includes(winner));
    assert.doesNotMatch(ui.hintChart.innerHTML,/NaN|Infinity/);
  }
}
if(process.argv.includes('--controls'))process.exit(0);
const requests=[],cases=[];
for(const [,args] of Object.values(presets)){
  const [mask,d,p,reg,,delta]=args;
  // Include the stationary control used in the price table.
  for(const cut of [...Array.from({length:472},(_,i)=>29+i),9999]){
    requests.push([mask,d,p,p,cut,delta].join(' '));
    cases.push([mask,d,p,reg,cut,delta]);
  }
}
const immediate=execFileSync(process.env.PYTHON||'python3',['-B','-c',`
import sys
from examples.phase_wait import timeline
for line in sys.stdin:
    mask,d,p,reg,cut,delta=line.split()
    print(*timeline(mask,int(d),int(p),-1,int(reg),motion=(int(cut),int(delta))))
`],{input:cases.map(c=>c.join(' ')).join('\n')+'\n',encoding:'utf8'}).trim().split('\n');
const stamps=s=>[s.commit,...s.rows.map(r=>r.g),...s.rows.map(r=>r.t)];
assert.equal(immediate.length,cases.length);
cases.forEach((c,i)=>assert.equal(stamps(simulate(c,'accept',0,0)).join(' '),immediate[i]));
let count=0;
for(const sensor of ['accept','valid'])for(const lag of [0,1])for(const policy of [1,2]){
  const lines=execFileSync('build/phase-wait',[sensor,String(lag),policy===1?'disable':'restart'],
    {input:requests.join('\n')+'\n',encoding:'utf8',maxBuffer:8*1024*1024}).trim().split('\n');
  assert.equal(lines.length,2*cases.length);
  for(const [i,c] of cases.entries()){
    const s=simulate(c,sensor,lag,policy);
    const row=[...stamps(s),...s.rows.map(r=>r.set),s.conflicts.length,...s.conflicts,...s.waits];
    assert.equal(row.join(' '),lines[2*i+c[3]],c.join(' '));
    count++;
  }
}
console.log(count,'learner timelines matched C++ and',cases.length,'immediate timelines matched Python');

if(process.argv.includes('--probe')){
  let checked=0;
  for(const sensor of ['accept','valid'])for(const lag of [0,1])for(const k of [0,1,2]){
    const lines=execFileSync('build/phase-wait',[sensor,String(lag),'restart',String(k)],
      {input:requests.join('\n')+'\n',encoding:'utf8',maxBuffer:8*1024*1024}).trim().split('\n');
    assert.equal(lines.length,2*cases.length);
    for(const [i,c] of cases.entries()){
      const s=simulate(c,sensor,lag,2,k);
      const row=[...stamps(s),...s.rows.map(r=>r.set),s.conflicts.length,...s.conflicts,
        s.probe,...s.rows.map(r=>r.first),...s.waits];
      assert.equal(row.join(' '),lines[2*i+c[3]],c.join(' '));
      checked++;
    }
  }
  console.log(checked,'probe timelines including first VALID matched C++');
}

if(process.argv.includes('--policy')){
  const experiments=trials.flatMap(([m,d,p,r,,dx])=>
    [...Array.from({length:472},(_,i)=>29+i),9999].map(t=>[m,d,p,r,t,dx]));
  const input=experiments.map(([m,d,p,,t,dx])=>[m,d,p,p,t,dx].join(' ')).join('\n')+'\n';
  let checked=0;
  for(const lag of [0,1])for(const k of [0,1,'adaptive']){
    const lines=execFileSync('build/phase-wait',['accept',String(lag),'restart',String(k)],
      {input,encoding:'utf8',maxBuffer:8*1024*1024}).trim().split('\n');
    assert.equal(lines.length,2*experiments.length);
    for(const [i,c] of experiments.entries()){
      const s=simulate(c,'accept',lag,2,k);
      const row=[...stamps(s),...s.rows.map(r=>r.set),s.conflicts.length,...s.conflicts,
        s.probe,...s.rows.map(r=>r.first),...s.waits];
      assert.equal(row.join(' '),lines[2*i+c[3]],c.join(' '));
      if(k==='adaptive'){
        const wait=simulate(c,'accept',lag,2).waits[0];
        assert.equal(s.choice?.t,wait);
      }
      checked++;
    }
  }
  console.log(checked,'policy timelines matched C++');
}

if(process.argv.includes('--hint')){
  const inputs=hintPairs.flatMap(([mask,h])=>[[h,97],[h-1,35]].map(([p,cut])=>[mask,61,p,h,cut,1]));
  let count=0;
  for(const k of [0,'adaptive','guarded']){
    const lines=execFileSync('build/phase-wait',['accept','0','restart',String(k)],
      {input:inputs.map(row=>row.join(' ')).join('\n')+'\n',encoding:'utf8'}).trim().split('\n');
    assert.equal(lines.length,2*inputs.length);
    for(const [i,[m,d,p,h,t,s]] of inputs.entries()){
      const r=simulate([m,d,p,0,t,s],'accept',0,2,k,h);
      const row=[...stamps(r),...r.rows.map(a=>a.set),r.conflicts.length,...r.conflicts,
        r.probe,...r.rows.map(a=>a.first),...r.waits];
      assert.equal(row.join(' '),lines[2*i]);
      count++;
    }
  }
  console.log(count,'hint timelines matched C++ and 202 error weights checked');
}
