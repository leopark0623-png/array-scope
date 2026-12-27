'use strict';
const fs=require('node:fs'),vm=require('node:vm'),assert=require('node:assert/strict');
const read=p=>fs.readFileSync(p,'utf8');
const html=read('trace-reader.html');
const nodes=new Map([...html.matchAll(/ id="(ob\w+)"/g)].map(m=>[m[1],{}]));
const hold=nodes.get('obHold');
hold.value=html.match(/id="obHold">.*?value="(\d)" selected/)[1];
const scripts=[...html.matchAll(/<script src="(examples\/output_buffer[^"]+)"/g)].map(m=>read(m[1]));
assert.equal(scripts.length,2);
const data=vm.runInNewContext(scripts.join('\n')+'\noutputStudy',{document:{getElementById:id=>nodes.get(id)}});
const plot=()=>nodes.get('obPlot').innerHTML+'\n';
const filename='examples/output_buffer.svg';
if(process.argv.includes('--write')) fs.writeFileSync(filename,plot());
assert.equal(plot(),read(filename));
for(let d=0;d<=3;d++){
  hold.value=String(d);
  hold.onchange();
  const cells=size=>[...plot().matchAll(new RegExp('font-size="'+size+'" fill="[^"]+">([^<]+)</text>','g'))].map(m=>m[1]);
  assert.deepEqual(cells(17),['Miss','Miss','Miss','60','Miss','56','Miss','51','50','48','50','48']);
  const expected=[];
  for(const group of data.cases){
    const r=group[d];
    expected.push(r.returns[0],r.accepted[0],r.grants[2],r.joint);
    assert.ok(nodes.get('obText').textContent.includes('read 3 granted at '+r.grants[2]+', joint finish '+r.joint));
  }
  assert.deepEqual(cells(18).map(Number),expected);
}
assert.equal(plot(),read(filename));
console.log('12 deadline cells and 4 paired replays verified');
