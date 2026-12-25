'use strict';
const fs=require('node:fs'),vm=require('node:vm'),assert=require('node:assert/strict');
const read=p=>fs.readFileSync(p,'utf8'),html=read('trace-reader.html');
const nodes=new Map([...html.matchAll(/ id="(\w+)"/g)].map(m=>[m[1],{selectedIndex:0}]));
const get=id=>nodes.get(id);
const scripts=[...html.matchAll(/<script src="(examples\/(?:reader|ring)[^"]*)"/g)].map(m=>read(m[1]));
assert.equal(scripts.length,4);
vm.runInNewContext(scripts.join('\n'),{document:{getElementById:get}});
const file='examples/ring.svg',plot=()=>get('ringChart').innerHTML;
if(process.argv.includes('--write'))fs.writeFileSync(file,plot()+'\n');
assert.equal(read(file),plot()+'\n');
let clocks=0;
for(const [i,last] of [24,7,14,85].entries()){
  get('ringCase').selectedIndex=i;
  get('ringCase').onchange();
  assert.equal(Number(get('ringTime').max),last);
  assert.match(get('ringEvent').textContent,[
    /Commit — Discard · job 1 read job 3/,/Early — Alias · job 1 read job 2 · identical bits/,
    /Early — Alias · job 1 read job 2 · different bits/,/Commit — Discard · job 1 read job 3/
  ][i]);
  assert.match(get('ringRows').innerHTML,[/Pinned|Intact/,/Wrong owner/,/Wrong data/,/Wrong data/][i]);
  for(let t=0;t<=last;t++){
    get('ringTime').value=String(t);
    get('ringTime').oninput();
    assert.ok(plot().includes('clock '+t+'</title>'));
    assert.doesNotMatch(plot(),/NaN|undefined|Infinity/);
    assert.equal((get('ringRows').innerHTML.match(/<tr>/g)||[]).length,3);
    if(i===0 && t===4)assert.match(get('ringRows').innerHTML,/Pinned/);
    if(i===3 && t===50)assert.match(get('ringEvent').textContent,/Alias · job 4 read job 6/);
    clocks++;
  }
}
get('ringCase').selectedIndex=0;
get('ringJump').onclick();
assert.equal(read(file),plot()+'\n');
console.log('Ring viewer checked',clocks,'clock selections');
