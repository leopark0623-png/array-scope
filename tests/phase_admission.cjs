// Run the offline panel with a minimal DOM and compare every choice to C++.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const {execFileSync} = require('node:child_process');
const html = fs.readFileSync('phase-admission.html','utf8');
const elements = {};
for (const [,id] of html.matchAll(/ id="(\w+)"/g)) {
  assert.ok(!elements[id]);
  elements[id] = {value:0};
}
const context = vm.createContext({document:{getElementById:id=>elements[id]}});
assert.ok(html.includes('src="examples/phase_bounds.js"'));
vm.runInContext(fs.readFileSync('examples/phase_bounds.js','utf8'),context);
vm.runInContext(html.split('<script>')[1].split('</script>')[0],context);
const cases = [];
for (let a=0; a<=54; ++a) {
  for (let p=0; p<5; ++p) {
    const bits = Array.from({length:61},(_,t)=>Number(t%5===p)).join('');
    cases.push([a,p,bits]);
  }
}
const input = cases.map(([a,p,bits])=>a+' '+bits+'\n').join('');
const starts = execFileSync('build/phase-admission',{input,encoding:'utf8'}).trim().split('\n');
assert.equal(starts.length,cases.length);
const {arrival,phase,cmd,cards,matrix,reset} = elements;
cases.forEach(([a,p],i)=>{
  arrival.value = a;
  arrival.oninput();
  phase.value = p;
  phase.onchange();
  assert.equal(cmd.textContent,'python3 -B examples/phase_admission.py --replay '+[a,p,starts[i],'peer'].join(' '));
  assert.equal(matrix.innerHTML.match(/ok picked/g).length,5);
  assert.ok(cards.innerHTML.includes('One sample · start '+starts[i]+'<'));
});
reset.onclick();
assert.ok(cards.innerHTML.includes('66 clocks'));
assert.ok(cards.innerHTML.includes('44 clocks'));
assert.ok(matrix.innerHTML.includes('146 / 44'));
assert.ok(cmd.textContent.endsWith('40 1 41 peer'));
console.log('275 panel selections agree with the C++ controller');
