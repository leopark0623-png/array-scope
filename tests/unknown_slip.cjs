const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const {execFileSync} = require('node:child_process');
const html = fs.readFileSync('onset.html','utf8');
const nodes = {};
for (const [,id] of html.matchAll(/ id="(\w+)"/g)) {
  assert.ok(!nodes[id]);
  nodes[id] = {value:0};
}
const context = vm.createContext({document:{getElementById:id=>nodes[id]}});
const data = fs.readFileSync('examples/unknown_slip.js','utf8');
const grid = JSON.parse(data.split(' = ')[1].trim().slice(0,-1));
vm.runInContext(data, context);
vm.runInContext(html.split('<script>')[1].split('</script>')[0], context);
const input = Array.from({length:55},(_,a)=>a+' '+'1'.repeat(61)+'\n').join('');
const starts = execFileSync('build/phase-admission',['--unknown'],{input,encoding:'utf8'})
  .trim().split('\n').map(Number);
assert.equal(starts.length,55);
starts.forEach((s,a)=>{
  const group = grid.find(row=>row[0]===s).slice(1);
  for(let p=0;p<5;p++) for(let b=48;b<=50;b++){
    nodes.a.value=a; nodes.p.value=p; nodes.b.value=b;
    nodes.a.oninput();
    assert.equal(nodes.launch.textContent,s);
    assert.equal(nodes.joint.textContent,Math.max(...group.map(r=>r[0])));
    assert.equal(nodes.peer.textContent,Math.max(...group.map(r=>r[6]))-a);
    const feasible = grid.filter(r=>r[0]>=a && r[p+1][12]<=150 && r[p+1][18]<=a+b);
    assert.equal(nodes.rows.innerHTML.split('>Pass<').length-1,feasible.length);
    assert.ok(nodes.commands.textContent.includes('--replay '+s+' '+p+' late-peer'));
  }
});
nodes.reset.onclick();
assert.match(nodes.proof.textContent,/^0 of .*at least 49 peer clocks/);
assert.equal(nodes.launch.textContent,30);
console.log('825 panel settings checked against the compiled launch rule and witness table');
