const assert = require('node:assert/strict');
const fs = require('node:fs');
const cp = require('node:child_process');
const vm = require('node:vm');
const page = fs.readFileSync('credits.html','utf8');
const ui = {};
for (const [,id] of page.matchAll(/ id="(\w+)"/g))
  ui[id] = {setAttribute(k,v){this[k]=v}};
ui.captures.textContent = page.split('id="captures">')[1].split('</script>')[0];
const data = JSON.parse(ui.captures.textContent);
vm.runInNewContext(page.split('<script>')[1].split('</script>')[0],
                   {document:{getElementById:id=>ui[id]}});
const input = fs.readFileSync('examples/bank-reset.txt','utf8');
const csv = fs.readFileSync('examples/credits.csv','utf8').trim().split('\n').slice(1);
assert.equal(csv.length,64);
let wins=0, total=0;
csv.forEach((line,i)=>{
  const [cut,...costs] = line.split(',').map(Number);
  assert.equal(cut,15+i);
  ui.sweep.oninput({target:{value:String(cut)}});
  assert.deepEqual(costs,data.sweep[i]);
  assert.equal(ui.tagged.textContent,costs[1]);
  assert.equal(ui.drain.textContent,costs[2]);
  wins += costs[2]<costs[1];
});
assert.equal(wins,49);
const codes = {load:'L',mac:'M',stall:'S',reset:'R',commit:'K',fragment:'F',copy:'C',store:'W',drain:'D',write:'W'};
for(const cut of [15,20]){
  ui[cut===15?'early':'later'].onclick();
  for(let m=0;m<4;m++){
    const depth=m<2?1:2;
    const policy=m%2?'tagged':'drain';
    const flags='--resume 1 --order snake --size 3 --banks 4 --bandwidth 3 --copy-width 1 '+
      '--stage 3 --recycle 1 --split-words 1 --read-ready 101 --write-ready 01 '+
      '--response-ready 10011 --trace 1 --replace 1 --commit-ready 001 --response elastic '+
      '--reset-at '+cut+' --credits '+depth+' --return-path '+policy+' --latency '+data.delays.join(',');
    const ref=JSON.parse(cp.execFileSync('build/arrayscope',flags.split(' '),{input,encoding:'utf8'}));
    ui['m'+m].onclick();
    const run=data.cases[cut][m];
    assert.equal(ui['v'+m].textContent,ref.trace.length+' clocks');
    assert.equal(data.budgets[m],ref.return_path.payload_bytes);
    assert.deepEqual(ref.c,data.result);
    assert.equal(run.phases.length,ref.trace.length);
    const slots=new Set();
    ref.trace.forEach((e,t)=>{
      total++;
      ui.clock.oninput({target:{value:String(t)}});
      assert.equal(run.phases[t],codes[e.phase]);
      const r=e.response||e.stale;
      const take=depth===1&&e.response?.ready?r.issued:e.collect;
      if(e.grants||r||take!=null){
        assert.deepEqual(run.events[t],[e.grants?.length||0,r?.issued??null,+!!r?.ready,+!!e.stale,take??null,e.tile,e.step]);
      }else assert.equal(run.events[t],undefined);
      if(e.stale?.ready)slots.delete(r.issued);
      if(take!=null)slots.delete(take);
      if(e.grants)slots.add(t);
      assert.equal(ui.take.textContent,take==null?'—':'#'+take);
      const seen=Array.from(ui.state.textContent.matchAll(/#(\d+)/g),x=>Number(x[1]));
      assert.deepEqual(seen,[...slots]);
    });
    ui.old.onclick();
    assert.match(ui.reply.textContent,/^(Drop|Hold) #13$/);
    ui.issue.onclick();
    assert.equal(ui.grant.textContent,'#'+ref.trace.find(e=>e.cycle>cut&&e.grants).cycle+' · 2 B');
    ui.last.onclick();
    assert.match(ui.state.textContent,/Published 80 bytes. First output = -6829/);
  }
}
console.log('Checked 64 budget pairs and 8 C++ replays across '+total+' clocks');
