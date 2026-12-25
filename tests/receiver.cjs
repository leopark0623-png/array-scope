'use strict';
const fs=require('node:fs'),vm=require('node:vm'),assert=require('node:assert/strict');
const read=p=>fs.readFileSync(p,'utf8');
const html=read('return-lane.html');
const nodes=new Map([...html.matchAll(/ id="(receiver\w+)"/g)].map(m=>[m[1],{}]));
const get=id=>nodes.get('receiver'+id);
const scripts=[...html.matchAll(/<script src="(examples\/receiver[^"]*)"/g)].map(m=>read(m[1]));
assert.equal(scripts.length,2);
const [,lo,hi,start]=html.match(/id="receiverTime" type="range" min="(\d+)" max="(\d+)" value="(\d+)"/);
get('Time').value=start;
const data=vm.runInNewContext(scripts.join('\n')+'\nreceiverData',{document:{getElementById:id=>nodes.get(id)}});
const plot=()=>get('Plot').innerHTML;
const file='examples/receiver.svg';
if(process.argv.includes('--write')) fs.writeFileSync(file,plot()+'\n');
assert.equal(read(file),plot()+'\n');
for(const [k,f] of [['pins','stimulus'],['control','control'],['fault','early']]){
  const rows=read('examples/receiver-'+f+'.txt').trim().split('\n').map(row=>row.split(' ').slice(1).map(Number));
  assert.deepEqual(JSON.parse(JSON.stringify(data[k])),rows);
}
assert.deepEqual([+lo,+hi,+start],[0,33,6]);
for(let i=0;i<34;i++){
  get('Time').value=i;
  get('Time').oninput();
  assert.match(plot(),/10 visible differences/);
  assert.equal(get('Text').textContent.includes('before'),data.control[i][3]!==data.fault[i][3]);
  get('Sparse').checked=true;
  get('Sparse').onchange();
  assert.ok(plot().includes('>0 visible differences'));
  assert.ok(!plot().includes('#ffaaa6'));
  assert.equal(get('Text').textContent.includes('No write sample'),!data.pins[i][5]);
  get('Sparse').checked=false;
  get('Sparse').onchange();
}
for(const [button,t] of [['Old',5],['Take',11],['First',6]]){
  get(button).onclick();
  assert.equal(get('At').textContent,String(t));
}
assert.equal(read(file),plot()+'\n');
console.log('34 clocks, two sampling modes, three buttons and SVG verified');
