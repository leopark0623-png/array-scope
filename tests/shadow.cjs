'use strict';
const fs=require('node:fs'),vm=require('node:vm'),assert=require('node:assert/strict');
const read=p=>fs.readFileSync(p,'utf8');
const html=read('return-lane.html');
const nodes=new Map([...html.matchAll(/ id="(shadow\w+)"/g)].map(m=>[m[1],{setAttribute(k,v){this[k]=v}}]));
const get=id=>nodes.get('shadow'+id);
const scripts=[...html.matchAll(/<script src="(examples\/shadow[^"]*)"/g)].map(m=>read(m[1]));
assert.equal(scripts.length,2);
const [,lo,hi,start]=html.match(/id="shadowTime" type="range" min="(\d+)" max="(\d+)" value="(\d+)"/);
get('Time').value=start;
const data=vm.runInNewContext(scripts.join('\n')+'\nshadowCapture',{document:{getElementById:id=>nodes.get(id)}});
const plot=()=>get('Plot').innerHTML;
const file='examples/shadow.svg';
if(process.argv.includes('--write')) fs.writeFileSync(file,plot()+'\n');
assert.equal(read(file),plot()+'\n');
const load=name=>JSON.parse(read('examples/shadow-'+name+'.json'));
const good=load('control'),bad=load('fault');
assert.deepEqual(JSON.parse(JSON.stringify(data)),{events:good.events.slice(0,9),control:good.shadow_writes,
  fault:bad.shadow_writes,output:good.c,commit:good.commit});
assert.deepEqual(good.events,bad.events);
assert.deepEqual([+lo,+hi,+start],[0,8,4]);
for(let i=+lo;i<=+hi;i++){
  get('Time').value=i;
  get('Time').oninput();
  assert.equal(get('At').textContent,String(i));
  assert.equal(plot().includes('Stale write detected'),i===4);
  assert.equal(plot().includes('Both writes enabled'),i===6||i===7);
  get('Toggle').onclick();
  assert.match(plot(),/Write enables hidden/);
  assert.equal(get('Toggle')['aria-pressed'],'false');
  assert.equal((plot().match(/>\?<\/text>/g)||[]).length,18);
  get('Toggle').onclick();
}
for(const [id,t] of [['Reset',1],['Reuse',5],['Old',4]]){
  get(id).onclick();
  assert.equal(get('At').textContent,String(t));
}
assert.equal(plot()+'\n',read(file));
console.log('9 clocks, masked and observed writes, 3 jumps and snapshot verified');
