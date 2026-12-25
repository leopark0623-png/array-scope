'use strict';
const fs=require('node:fs'),vm=require('node:vm'),assert=require('node:assert/strict');
const read=p=>fs.readFileSync(p,'utf8'),html=read('trace-reader.html');
const nodes=new Map([...html.matchAll(/ id="(\w+)"/g)].map(m=>[m[1],{}]));
const get=id=>nodes.get(id);
const scripts=[...html.matchAll(/<script src="(examples\/reader[^"]*)"/g)].map(m=>read(m[1]));
assert.equal(scripts.length,2);
vm.runInNewContext(scripts.join('\n'),{document:{getElementById:get}});
const file='examples/reader.svg',plot=()=>get('chart').innerHTML;
if(process.argv.includes('--write')) fs.writeFileSync(file,plot()+'\n');
assert.equal(read(file),plot()+'\n');
assert.match(get('summary').textContent,/overflows on job 2/);
for(const [i,last] of [80,69,113,6].entries()){
  get('scenario').value=String(i);
  get('scenario').onchange();
  assert.equal(Number(get('cursor').max),last);
  if(i===2)assert.match(get('summary').textContent,/Reserved discards the old reply for job 7/);
  for(let t=0;t<=last;t++){
    get('cursor').value=String(t);get('cursor').oninput();
    assert.ok(plot().includes('clock '+t+'</title>'));
    assert.doesNotMatch(plot(),/NaN|undefined/);
    assert.equal((get('rows').innerHTML.match(/<tr>/g)||[]).length,3);
    if(i===0&&t===19)assert.match(get('summary').textContent,/promised more/);
  }
}
get('scenario').value='0';get('jump').onclick();
assert.equal(read(file),plot()+'\n');
console.log('Four scenarios and 272 clock selections verified');
