const fs=require('node:fs'),vm=require('node:vm'),assert=require('node:assert/strict');
const html=fs.readFileSync('disturbance.html','utf8'),ui={};
for(const [,id] of html.matchAll(/ id="([a-z]+)"/g))ui[id]={innerHTML:''};
const buttons=Array.from({length:54},()=>({focus(){}}));
ui.strip.querySelectorAll=()=>buttons;
const ctx=vm.createContext({document:{getElementById:id=>ui[id]}});
for(const [,path] of html.matchAll(/<script src="([^"]+)"><\/script>/g))
  vm.runInContext(fs.readFileSync(path,'utf8'),ctx);
vm.runInContext(html.split('<script>')[1].split('</script>')[0],ctx);
const {cases,waits}=vm.runInContext('study',ctx);
const {policies,rows}=vm.runInContext('repair',ctx);
const baseline=vm.runInContext(fs.readFileSync('examples/feedback.js','utf8')+'\nfeedback',ctx);
assert.equal(waits.join(''),baseline.waits.join(''));
assert.equal(cases.length,60);
assert.equal(new Set(cases.map(c=>c.key.join())).size,60);
assert.equal(rows.length,240);
const trials=new Map(rows.map(([h,r,t,k,d])=>[[...k,d].join(),{h,r,t}]));
assert.equal(trials.size,240);
let count=0,late=0,changed=0,pinned=0,first=0,worst=0;
for(const c of cases){
  const base=baseline.rows.find(b=>b.offset.join()===c.key.join());
  assert.deepEqual([c.index,c.reset,c.clocks],[base.address,base.reset,base.dynamic]);
  const mask='001101'.repeat(100).slice(c.key[0]);
  let prev=-1;
  for(const [tick,release,r,i,time,control] of [[null,null,c.reset,c.index,c.clocks,c.clocks],...c.events]){
    if(tick!==null){
      assert.ok(tick>prev&&tick<c.clocks);
      prev=tick;
      assert.equal(mask[tick],'1');
      assert.equal(release,mask.indexOf('1',tick+1));
      count++;late+=time>479;changed+=waits[i]!==waits[c.index];
      pinned+=time>479&&control<=479;first+=tick<3&&time>479;worst=Math.max(worst,time);
      if(waits[i]===waits[c.index])assert.equal(time,control);
    }
    const h=[...mask.slice(0,6)].map((b,j)=>j===tick?'0':b).join('');
    assert.equal(i,2*parseInt(h.slice(0,3),2)+r%2);
    if(tick===null||tick<6){
      const trial=trials.get([...c.key,tick].join());
      assert.equal(trial.h,h);assert.equal(trial.r,r);
      assert.equal(trial.t[waits[i]],time);assert.equal(trial.t[waits[c.index]],control);
    }
  }
}
assert.deepEqual([count,late,changed,pinned,first,worst],[3190,385,55,13,16,484]);
assert.equal(ui.miss.textContent,385);
assert.match(ui.chart.innerHTML,/483 · late by 4/);
assert.equal(policies.length,8);
for(const [ix,p] of policies.entries()){
  assert.equal(p.table.length,2<<p.bits);
  // For each observable group enumerate both outputs, rejecting a changed
  // clean action or, when requested, any newly late run. Prefer the old bit on ties.
  for(const [addr,w] of p.table.entries()){
    const original=waits[2*(addr>>>(p.bits-2))+addr%2];
    const group=rows.filter(([h,r])=>parseInt(h.slice(0,p.bits),2)*2+r%2===addr);
    function cost(bit){
      const banned=group.some(([,,,k,d])=>d===null&&original!==bit);
      if(banned||p.protect&&group.some(([,,t])=>t[original]<=479&&t[bit]>479))return Infinity;
      return group.filter(([,,t])=>t[bit]>479).length;
    }
    assert.equal(w,cost(0)===cost(1)?original:Number(cost(1)<cost(0)));
  }
  ui.policy.value=String(ix);ui.policy.onchange();
  assert.deepEqual([ui.saved.textContent,ui.lost.textContent,ui.miss.textContent],
    [[0,0,385],[3,1,383],[2,0,383],[6,1,380],[6,0,379],[9,1,377],[6,0,379],[9,1,377]][ix]);
}
ui.gain.onclick();assert.match(ui.chart.innerHTML,/473 · met/);
ui.policy.value='5';ui.policy.onchange();
ui.left.onclick();assert.match(ui.chart.innerHTML,/476 · met<\/b><\/div><div class="bar">[^]*$/);
assert.match(ui.why.textContent,/recovers/);
ui.right.onclick();assert.match(ui.detail.innerHTML,/001001.*280 · row 8/);
assert.match(ui.why.textContent,/costs 10/);
ui.peak.onclick();assert.match(ui.job.textContent,/prefetch/);
for(const [j,c] of cases.entries()){
  ui.start.value=j;ui.start.onchange();
  assert.equal(ui.strip.innerHTML.match(/<button/g).length,c.events.length);
  buttons[c.events.length-1].onclick();
  assert.equal(ui.event.textContent,'Read at '+c.events.at(-1).slice(0,2).join(' → '));
}
console.log('Verified 3190 denials, 240 paired decisions, 8 policy tables and all start selectors.');
