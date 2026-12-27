const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const {execFileSync} = require('node:child_process');
const html = fs.readFileSync('sample38.html', 'utf8');
const nodes = {};
for (const [,id] of html.matchAll(/ id="(\w+)"/g)) {
  assert.ok(!nodes[id]);
  nodes[id] = {value:'auto'};
}
const ctx = vm.createContext({document:{getElementById:id=>nodes[id]}});
const data = fs.readFileSync(html.match(/<script src="([^"]+)"/)[1],'utf8');
const cases = JSON.parse(data.split(' = ')[1].trim().slice(0,-1));
vm.runInContext(data,ctx);
vm.runInContext(html.split('<script>')[1].split('</script>')[0],ctx);
const pattern = '00010'.repeat(14);
const waves = [pattern.slice(0,38)+'0'+pattern.slice(38,60), pattern.slice(0,61)];
const input = waves.map(bits=>'34 '+bits+'\n').join('');
const starts = execFileSync('build/phase-admission',['--sample38'],{input,encoding:'utf8'})
  .trim().split('\n').map(Number);
assert.deepEqual(starts,[41,39]);
const clocks = nodes.clock.innerHTML.split('<tbody>')[1].split('<tr>').slice(1);
assert.equal(clocks.length,2);
clocks.forEach((row,i)=>{
  assert.equal([...row.matchAll(/<td [^>]*>(\d)<\/td>/g)].map(m=>m[1]).join(''),waves[i].slice(32,45));
});
for (const mode of ['39','41','auto']) {
  nodes.rule.value = mode;
  nodes.rule.onchange();
  const runs = cases.filter(r=>r.start===(mode==='auto'?starts[Number(r.onset===68)]:Number(mode)));
  assert.equal(runs.length,4);
  assert.equal(nodes.rows.innerHTML.split('class="miss"').length-1,mode==='auto'?0:1);
  const rows = nodes.rows.innerHTML.split('<tr>').slice(1);
  runs.forEach((r,i)=>{
    assert.deepEqual([...rows[i].matchAll(/<td[^>]*>([^<]+)<\/td>/g)].map(m=>m[1]),
      [r.name,r.onset,r.start,r.joint,r.peer-34].map(String));
    for (const seq of [r.accepted,r.deliveries]) assert.ok(nodes.events.innerHTML.includes(seq.join(', ')));
  });
}
console.log('Two waveforms, three launch rules and twelve replay rows agree');
