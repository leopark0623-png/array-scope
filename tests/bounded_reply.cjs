'use strict';
const fs=require('node:fs'),vm=require('node:vm'),assert=require('node:assert/strict');
const read=p=>fs.readFileSync(p,'utf8'),html=read('trace-reader.html');
const nodes=new Map([...html.matchAll(/ id="([\w-]+)"/g)].map(m=>[m[1],{selectedIndex:0}]));
const get=id=>nodes.get(id);
const scripts=[...html.matchAll(/<script src="(examples\/bounded_reply[^"]*)"/g)].map(m=>read(m[1]));
assert.equal(scripts.length,2);
const data=vm.runInNewContext(scripts.join('\n')+'\nboundedReply',{document:{getElementById:get}});
const file='examples/bounded_reply.svg',plot=()=>get('boundedChart').innerHTML;
if(process.argv.includes('--write'))fs.writeFileSync(file,plot()+'\n');
assert.equal(read(file),plot()+'\n');
assert.match(get('boundedSummary').textContent,/Clock 87 .*passed W6 and W7/);
let count=0;
for(const [k,p] of data.panels.entries()){
  get('boundedCase').selectedIndex=k;
  get('boundedCase').onchange();
  assert.equal(get('boundedEdge').value,p.focus);
  for(let i=0;i<=get('boundedEdge').max;i++){
    get('boundedEdge').value=String(i);
    get('boundedEdge').oninput();
    assert.doesNotMatch(plot(),/NaN|undefined|Infinity/);
    assert.ok(plot().includes('clock '+(p.start+i)+'</title>'));
    const summary=get('boundedSummary').textContent;
    p.rows.forEach((trace,n)=>{
      const [arr,out,op,passed]=trace[i];
      assert.ok(summary.includes((n?'Bounded':'Ordered')+' · arrival '+(arr||'none')+
        ' · retired '+(out||'none')+' · event '+op));
      if(passed.length)assert.ok(summary.includes('passed '+passed.join(' and ')));
      assert.ok(plot().includes(p.times[n]+' clocks'));
    });
    count++;
  }
}
assert.equal(count,48);
console.log(count,'bounded reply selections checked');
