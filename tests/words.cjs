const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const {execFileSync} = require('node:child_process');
const page = fs.readFileSync('words.html','utf8');
const element = ()=>({children:[],style:{setProperty(k,v){this[k]=v}},
  setAttribute(k,v){this[k]=v},appendChild(b){this.children.push(b)}});
const fields = Object.fromEntries([...page.matchAll(/ id="(\w+)"/g)].map(m=>[m[1],element()]));
const context = vm.createContext({document:{getElementById:id=>fields[id],createElement:element}});
vm.runInContext(page.split('<script>')[1].split('</script>')[0],context);
const table = fs.readFileSync('examples/words.csv','utf8').trim().split('\n').slice(1);
const input = fs.readFileSync('examples/word-vector.txt');
assert.equal(table.length,255);
let checked=0;
for(const [index,line] of table.entries()){
  const [mask,,x,y,bx,by,winner] = line.split(',');
  assert.equal(mask,(index+1).toString(2).padStart(8,'0'));
  fields.all.onclick();
  [...mask].forEach((bit,i)=>{if(bit==='0')fields.bits.children[i].onclick()});
  assert.ok(fields.mask.textContent.startsWith(mask));
  assert.ok(fields.result.textContent.toLowerCase().startsWith(winner));
  for(const i of [0,1]){
    const args = ('--size 8 --resume 1 --order snake --recycle 1 --bandwidth 5 --banks 8 '+
      '--copy-width 3 --copy-order idle --split-words 1 --trace 1 --align-reads '+i+' --read-ready '+mask).split(' ');
    const run=JSON.parse(execFileSync('build/arrayscope',args,{input}));
    assert.equal(run.stats.cycles,Number(i?y:x));
    assert.equal(run.stats.blocked,Number(i?by:bx));
    const events=context.schedule(mask,!!i);
    assert.equal(events.length,run.trace.length);
    for(const [t,e] of run.trace.entries()){
      const [phase,panel,offset,size]=events[t];
      const beat=e.fragment||e;
      assert.equal(phase,e.valid&&!e.ready?'wait':e.phase);
      assert.equal(panel,beat.panel);
      assert.equal(offset,phase==='mac'?e.step:beat.offset);
      assert.equal(size,beat.data.length/2);
      context.seek(t);
      assert.equal(fields['info'+i].textContent,context.describe(events[t]));
      checked++;
    }
  }
}
fields.even.onclick();
assert.equal(fields.result.textContent,'Buffered saves 12 clocks');
fields.burst.onclick();
assert.equal(fields.result.textContent,'Aligned saves 14 clocks');
fields.prev.onclick();
assert.ok(fields.info0.textContent.includes('Save 2 B'));
fields.next.onclick();
assert.ok(fields.info0.textContent.includes('saved A[8…9]'));
console.log('Checked '+checked+' C++ clocks across 255 masks and both write policies');
