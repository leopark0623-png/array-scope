// Compare live controls with C++ plans and independent reverse costs.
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
for(const tag of ['<script>','<script id="planner">','<script id="observer">', '<script id="transferObserver">'])
  vm.runInContext(page.split(tag)[1].split('</script>')[0],ctx);
const rows=JSON.parse(ui.data.textContent);
const still=require('node:fs').readFileSync('examples/stationary.csv','utf8').trim().split('\n').slice(1).map(line=>line.split(',').slice(1).map(Number));
const calendars=[rows.map(r=>[r[1],r[3]]),still];
const refs=calendars.map(r=>{
  const input='64 3 2\n'+r.map(pair=>pair.join(' ')).join('\n')+'\n';
  return execFileSync('build/finite-oracle',{input,encoding:'utf8'}).trim().split('\n').map(l=>+l.split(' ')[0]);
});
const calls=[],plans=[];
function check(){
  const p=+ui.shiftPhase.value,c=+ui.shiftSetup.value===3?1:0;
  const cells=Array.from(ui.shiftPlans.innerHTML.matchAll(/<td>([\d, ]+)<\/td>/g),m=>m[1].split(', ').map(Number));
  assert.equal(cells.length,6);
  return calendars.map((r,i)=>{
    const t=r[p][c],u=r[(p+t)%r.length][0],lower=refs[i][p*2+c];
    const a=t+(+ui.shiftA.value),b=u+(+ui.shiftB.value);
    calls.push(a+' '+b);
    plans.push([...cells[i],...cells[i+2]]);
    assert.deepEqual(cells[i+4],[17,32,51]);
    const caption=ui['shiftRead'+i].textContent;
    assert.ok(caption.startsWith('Read '+a+', '+b+' · bins '+(a>>6)+', '+(b>>4)+' · '));
    assert.ok(caption.endsWith('best '+lower));
    const extra=Array.from(ui['shiftPlot'+i].innerHTML.matchAll(/>(\d+)<\/text>/g),m=>+m[1]);
    assert.equal(extra.length,3);
    extra.forEach((v,j)=>{
      let now=p;
      for(let k=0;k<64;k++){
        if(cells[2*j+i].includes(k))now+=2;
        now+=r[now%r.length][k?0:c];
      }
      assert.equal(now-p-lower,v);
    });
    return extra;
  });
}
for(const [id,i,result] of [['shiftPeak',1,[546,396,396]],['shiftWin',0,[1116,324,324]],['shiftLoss',0,[90,798,798]],['shiftNoise',1,[106,396,190]]]){
  ui[id].onclick();
  assert.deepEqual(check()[i],result);
}
for(let p=0;p<2112;p++)for(const c of [1,3]){
  ui.shiftPhase.value=p;ui.shiftSetup.value=c;
  ui.shiftA.value=0;ui.shiftB.value=0;
  ui.shiftPhase.oninput();check();
}
const answers=execFileSync('build/paired-pause',['--compare'],{input:calls.join('\n'),encoding:'utf8'}).trim().split('\n');
assert.equal(answers.length,calls.length);
answers.forEach((line,i)=>assert.deepEqual(line.trim().split(/\s+/).slice(3).map(Number),plans[i]));
console.log('Checked '+calls.length+' calendar replays against C++ plans and optimum costs');
