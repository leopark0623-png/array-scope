// Check every panel row against the compiled controller, including its replay command.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const {execFileSync} = require('node:child_process');
const html = fs.readFileSync('phase-slip.html','utf8');
const nodes = {};
for(const [,id] of html.matchAll(/ id="(\w+)"/g)){
  assert.ok(!nodes[id]);
  nodes[id]={value:0};
}
const context=vm.createContext({document:{getElementById:id=>nodes[id]}});
for(const [,file] of html.matchAll(/<script src="(examples\/phase_\w+.js)">/g))
  vm.runInContext(fs.readFileSync(file,'utf8'),context);
vm.runInContext(html.split('<script>')[1].split('</script>')[0],context);
const cases=[];
for(let a=0;a<=54;a++)for(let p=0;p<5;p++)for(let late=0;late<2;late++){
  let bits=('0'.repeat(p)+'1'+'0'.repeat(4-p)).repeat(13);
  if(late)bits=bits.slice(0,41)+'0'+bits.slice(41);
  cases.push([a,p,late,bits.slice(0,61)]);
}
const input=cases.map(([a,p,late,bits])=>a+' '+bits+'\n').join('');
const starts=execFileSync('build/phase-admission',['--slip'],{input,encoding:'utf8'}).trim().split('\n');
assert.equal(starts.length,cases.length);
for(const budget of [49,50,51]){
  cases.forEach(([a,p,late,bits],i)=>{
    context.preset(a,p,budget);
    for(let t=35;t<=50;t++)assert.equal(context.ready(p,late,t),bits[t]==='1');
    const row=nodes.rows.innerHTML.split('<tr>')[1+late];
    assert.ok(row.includes('<td>'+starts[i]+'</td><td class='));
    if(budget>=50)assert.ok(!row.includes('miss'));
    assert.ok(nodes.commands.innerHTML.includes('--replay '+starts[i]+' '+(p+5*late)+' '));
  });
}
nodes.conflict.onclick();
assert.ok(nodes.rows.innerHTML.includes('<td>Fixed</td><td>39</td>'));
assert.ok(nodes.rows.innerHTML.includes('<td>Stretched</td><td>38</td>'));
nodes.sample.onclick();
assert.ok(nodes.commands.innerHTML.includes('--replay 47 2 '));
assert.ok(nodes.commands.innerHTML.includes('--replay 48 7 '));
console.log('550 controller decisions at three budgets, both presets and waveform bits agree');
