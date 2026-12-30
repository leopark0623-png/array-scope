// Exercise the offline page and compare every selectable change clock.
const assert=require('node:assert/strict'),vm=require('node:vm');
const {execFileSync}=require('node:child_process');
const html=require('node:fs').readFileSync('phase-drift.html','utf8');
const ui=Object.fromEntries([...html.matchAll(/\bid="(\w+)"/g)].map(m=>[m[1],{
  setAttribute(key,value){this[key]=value}
}]));
const {simulate,presets}=vm.runInNewContext(html.split('<script>')[1].split('</script>')[0]+
  '\n;({simulate,presets})',{document:{getElementById:id=>ui[id]}});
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
if(process.argv.includes('--controls'))process.exit(0);
const requests=[],cases=[];
for(const [,args] of Object.values(presets)){
  const [mask,d,p,reg,,delta]=args;
  for(let cut=29;cut<=500;cut++){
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
