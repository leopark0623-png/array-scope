'use strict';
const fs=require('node:fs'),vm=require('node:vm'),assert=require('node:assert/strict');
const read=p=>fs.readFileSync(p,'utf8'),html=read('trace-reader.html');
const nodes=new Map([...html.matchAll(/ id="([\w-]+)"/g)].map(m=>[m[1],{selectedIndex:0}]));
const get=id=>nodes.get(id);
const scripts=[...html.matchAll(/<script src="(examples\/split_reply[^"]*)"/g)].map(m=>read(m[1]));
assert.equal(scripts.length,2);
const data=vm.runInNewContext(scripts.join('\n')+'\nsplitReply',{document:{getElementById:get}});
const file='examples/split_reply.svg',plot=()=>get('splitChart').innerHTML;
if(process.argv.includes('--write'))fs.writeFileSync(file,plot()+'\n');
assert.equal(read(file),plot()+'\n');
assert.match(get('splitSummary').textContent,/Clock 98 .*Waiting reads 2 .*First read 4/);
let count=0;
for(const [k,p] of data.panels.entries()){
  get('splitCase').selectedIndex=k;
  get('splitCase').onchange();
  assert.equal(get('splitEdge').max,p.rows.length-1);
  for(const [i,[arr,a,n,head,out]] of p.rows.entries()){
    get('splitEdge').value=String(i);
    get('splitEdge').oninput();
    assert.doesNotMatch(plot(),/NaN|undefined|Infinity/);
    assert.ok(plot().includes('clock '+(p.start+i)+'</title>'));
    const summary=get('splitSummary').textContent;
    for(const part of ['Arrival '+(arr||'none'),'Retired '+(out||'none'),'Waiting ACKs '+a,
                       'Waiting reads '+n,'First read '+(head<0?'none':head)])
      assert.ok(summary.includes(part));
    count++;
  }
}
console.log(count,'split reply clock selections checked');
