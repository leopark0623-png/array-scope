'use strict';
const fs=require('node:fs'),vm=require('node:vm'),assert=require('node:assert/strict');
const read=p=>fs.readFileSync(p,'utf8');
const html=read('trace-reader.html');
const nodes=new Map([...html.matchAll(/ id="(ss\w+)"/g)].map(m=>[m[1],{}]));
const get=id=>nodes.get('ss'+id);
get('Read').value=html.match(/id="ssRead">.*?selected>(\d+)/)[1];
const scripts=[...html.matchAll(/<script src="(examples\/sink_stall[^"]+)"/g)].map(m=>read(m[1]));
assert.equal(scripts.length,2);
const data=vm.runInNewContext(scripts.join('\n')+'\nsinkStall',{document:{getElementById:id=>nodes.get(id)}});
const plot=()=>get('HoldPlot').innerHTML+'\n';
const filename='examples/sink_stall.svg';
if(process.argv.includes('--write')) fs.writeFileSync(filename,plot());
assert.equal(plot(),read(filename));
for(let i=1;i<=8;i++){
  get('Read').value=String(i);
  get('Read').onchange();
  const runs=[data.cases[0][0],data.cases[0][i],data.cases[1][i]];
  const expected=runs.flatMap(r=>Array.from(r.accepted));
  const actual=[...plot().matchAll(/<circle cx="(\d+)"/g)].map(m=>20+(Number(m[1])-188)/14);
  assert.deepEqual(actual,expected);
  assert.equal((plot().match(/width="14" height="14"/g)||[]).length,2);
  assert.ok(get('Text').textContent.includes('Original table finishes in '+runs[1].joint+' clocks'));
}
get('Reset').onclick();
assert.equal(plot(),read(filename));
console.log('8 hold positions, 192 acceptances and default chart verified');
