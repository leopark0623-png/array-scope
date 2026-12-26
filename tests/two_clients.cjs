'use strict';
const fs=require('node:fs'), vm=require('node:vm'), assert=require('node:assert/strict');
const read=p=>fs.readFileSync(p,'utf8');
const html=read('two-clients.html');
const nodes=new Map([...html.matchAll(/ id="(\w+)"/g)].map(m=>[m[1],{}]));
const el=id=>nodes.get(id);
const cases=[...html.matchAll(/<option value="(\w+)"/g)].map(m=>m[1]);
el('scenario').value=cases[0];
const scripts=[...html.matchAll(/<script src="([^"]+)"/g)].map(m=>read(m[1]));
assert.equal(scripts.length,2);
const data=vm.runInNewContext(scripts.join('\n')+'\ntwoClients',{document:{getElementById:el}});
assert.deepEqual(Object.keys(data),cases);
const plot=()=>el('chart').innerHTML, file='examples/two_clients.svg';
assert.match(plot(),/42 clocks later/);
if(process.argv.includes('--write'))fs.writeFileSync(file,plot()+'\n');
assert.equal(read(file),plot()+'\n');
el('swap').onclick();
assert.match(plot(),/Same finish/);
assert.equal(el('edge').textContent,'214 · reset');
el('swap').onclick();
assert.equal(el('edge').textContent,'215 · reset');
const clock=el('clock');
let total=0;
for(const name of cases) {
  el('scenario').value=name;
  el('scenario').onchange();
  const {runs,results}=data[name];
  assert.equal(results[0]+results[1]+results[2],96);
  assert.doesNotMatch(plot(),/NaN|undefined|Infinity/);
  assert.equal(+clock.max,Math.max(...runs.map(r=>r.finish))-1);
  const seq=(n,kind='Trace')=>n<0?'—':kind+' '+n;
  for(let t=0;t<=+clock.max;t++){
    clock.value=String(t);
    clock.oninput();
    const cells=[...el('events').innerHTML.matchAll(/<td>([^<]+)<\/td>/g)].map(m=>m[1]);
    assert.equal(cells.length,8);
    let reset=false;
    for(const run of runs){
      const row=run.events.find(e=>e[0]===t);
      const [issue,grant,reply,delivery]=cells.splice(0,4);
      assert.equal(delivery,seq(run.delivered.indexOf(t)));
      if(!row){
        assert.deepEqual([issue,grant,reply],['—','—','—']);
        continue;
      }
      reset ||= !!row[1];
      assert.equal(issue,seq(row[2]));
      assert.equal(grant,row[4]<0?seq(row[3]):seq(row[4],'Peer'));
      assert.equal(reply,row[7]<0?seq(row[5])+(row[6]?' cancelled':''):seq(row[7],'Peer'));
    }
    assert.equal(el('edge').textContent.includes('reset'),reset);
    total++;
  }
  for(const key of ['back','next']) {
    while(!el(key).disabled){
      const t=+clock.value;
      el(key).onclick();
      assert.ok(key==='back'?+clock.value<t:+clock.value>t);
    }
    assert.equal(+clock.value,key==='back'?0:+clock.max);
  }
}
console.log('Checked',total,'clock selections, four schedules, reset switch and exported plot');
