// Exercise every reachable pair through the controls and compare C++ plans.
const assert=require('node:assert/strict'),vm=require('node:vm');
const {execFileSync}=require('node:child_process');
const page=require('node:fs').readFileSync('phase-gaps.html','utf8');
const ui=Object.fromEntries([...page.matchAll(/\bid="(\w+)"/g)].map(m=>[m[1],{}]));
ui.data.textContent=page.split('<script id="data" type="application/json">')[1].split('</script>')[0];
for(const [tag] of page.matchAll(/<input [^>]+>/g)){
  ui[tag.match(/id="(\w+)"/)[1]].value=tag.match(/value="(-?\d+)"/)[1];
}
for(const [,id,v] of page.matchAll(/<select id="(\w+)"><option value="(\w+)"/g))ui[id].value=v;
const ctx=vm.createContext({document:{getElementById:id=>ui[id]}});
for(const tag of ['<script>','<script id="planner">','<script id="observer">', '<script id="pairedObserver">'])
  vm.runInContext(page.split(tag)[1].split('</script>')[0],ctx);
const rows=JSON.parse(ui.data.textContent);
function result(){
  const cells=Array.from(ui.pairCosts.innerHTML.matchAll(/<td>([\d, ]+)<\/td>/g),m=>m[1]);
  assert.equal(cells.length,12);
  const lower=Number(ui.pairRead.textContent.split('optimum ')[1]);
  const plans=[],extras=[];
  for(let i=0;i<12;i+=3){
    const plan=cells[i].split(', ').map(Number);
    let now=+ui.pairPhase.value;
    for(let j=0;j<64;j++){
      if(plan.includes(j))now+=2;
      now+=rows[now%rows.length][j===0?+ui.pairSetup.value:1];
    }
    assert.equal(now-ui.pairPhase.value,+cells[i+1]);
    assert.equal(now-ui.pairPhase.value-lower,+cells[i+2]);
    extras.push(+cells[i+2]);
    if(i!==9)plans.push(...plan);
    else assert.deepEqual(plan,[17,32,51]);
  }
  return {plans,extras};
}
for(const [id,losses] of [['pairWin',[1088,468,80,858]],['pairLoss',[258,1116,1182,1182]],['pairNoise',[288,1212,1212,816]]]){
  ui[id].onclick();
  assert.deepEqual(result().extras,losses);
}
ui.pairPeak.onclick();
assert.equal(result().extras[2],1234);
const seen=new Set(),calls=[],answers=[];
for(let p=0;p<rows.length;p++)for(const c of [1,3]){
  const t=rows[p][c],u=rows[(p+t)%rows.length][1];
  for(let e=-2;e<=2;e++)for(let f=-2;f<=2;f++){
    const key=[(t+e)>>3,(u+f)>>3].join(', ');
    if(seen.has(key))continue;
    seen.add(key);
    ui.pairPhase.value=p;ui.pairSetup.value=c;ui.pairA.value=e;ui.pairB.value=f;
    ui.pairB.oninput();
    assert.ok(ui.pairRead.textContent.includes('bins '+key+' ·'));
    calls.push([t+e,u+f].join(' '));
    answers.push(...result().plans);
  }
}
assert.equal(seen.size,98);
const cpp=execFileSync('build/paired-pause',{input:calls.join('\n'),encoding:'utf8'});
assert.deepEqual(answers,cpp.trim().split(/\s+/).map(Number));
console.log('All 98 reachable pairs matched C++ and four replays passed');
