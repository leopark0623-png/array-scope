'use strict';
const fs=require('node:fs'),vm=require('node:vm'),assert=require('node:assert/strict');
const read=p=>fs.readFileSync(p,'utf8'),html=read('capture.html');
const nodes=new Map([...html.matchAll(/ id="(\w+)"/g)].map(m=>[m[1],{}]));
const get=id=>nodes.get(id);
const scripts=[...html.matchAll(/<script src="(examples\/capture[^"]*)"/g)].map(m=>read(m[1]));
assert.equal(scripts.length,2);
vm.runInNewContext(scripts.join('\n'),{document:{getElementById:get}});
const file='examples/capture.svg',plot=()=>get('chart').innerHTML;
if(process.argv.includes('--write')) fs.writeFileSync(file,plot()+'\n');
assert.equal(read(file),plot()+'\n');
assert.match(get('rows').innerHTML,/4, 8/);
for(const pattern of ['0','1']) {
  get('preset').value=pattern;
  get('preset').onchange();
  for(const depth of ['1','2','3']) {
    get('slots').value=depth;get('slots').onchange();
    for(let phase=0;phase<28;phase++) {
      get('phase').value=phase;get('phase').oninput();
      assert.equal((get('rows').innerHTML.match(/<tr>/g)||[]).length,4);
      assert.ok(plot().includes('16 grants / 28 clocks'));
    }
  }
}
for(const mask of ['1','0'.repeat(28),'1'.repeat(27)+'?']){
  get('mask').value=mask;get('mask').oninput();assert.equal(plot(),'');
}
get('mask').value='1'+'0'.repeat(27);get('mask').oninput();
assert.ok(plot().includes('1 grant / 28 clocks'));
get('reset').onclick();
assert.equal(read(file),plot()+'\n');
console.log('672 preset comparisons, custom service, errors and replay passed');
