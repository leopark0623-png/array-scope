'use strict';
const fs=require('node:fs'),vm=require('node:vm'),assert=require('node:assert/strict');
const read=p=>fs.readFileSync(p,'utf8'),html=read('trace-reader.html');
const nodes=new Map([...html.matchAll(/ id="(\w+)"/g)].map(m=>[m[1],{selectedIndex:0}]));
const get=id=>nodes.get(id);
get('arrivalDepth').selectedIndex=3;
const scripts=[...html.matchAll(/<script src="(examples\/spill_arrivals[^"]*)"/g)].map(m=>read(m[1]));
assert.equal(scripts.length,2);
vm.runInNewContext(scripts.join('\n'),{document:{getElementById:get}});
const file='examples/spill_arrivals.svg',plot=()=>get('arrivalChart').innerHTML;
if(process.argv.includes('--write'))fs.writeFileSync(file,plot()+'\n');
assert.equal(read(file),plot()+'\n');
for(const [i,dates] of [[57,59,63,64],[63,64,65,66],[81]].entries()){
  get('arrivalCase').selectedIndex=i;
  get('arrivalCase').onchange();
  for(let cap=0;cap<=4;cap++){
    get('arrivalDepth').selectedIndex=cap;
    get('arrivalDepth').onchange();
    assert.doesNotMatch(plot(),/NaN|undefined|Infinity/);
    assert.ok(plot().includes(cap<dates.length?'First overflow at clock '+dates[cap]:'All responses fit'));
    assert.ok(get('arrivalSummary').textContent.includes('arrives at '+dates[0]+'.'));
  }
}
console.log('15 return-buffer selections checked');
