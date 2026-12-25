'use strict';
const fs=require('node:fs'),vm=require('node:vm'),assert=require('node:assert/strict');
const read=path=>fs.readFileSync(path,'utf8');
const html=read('return-lane.html');
const nodes=new Map([...html.matchAll(/ id="(\w+)"/g)].map(m=>[m[1],{}]));
const get=id=>nodes.get(id);
const scripts=[...html.matchAll(/<script src="(examples\/turns[^"]*)"/g)].map(m=>read(m[1]));
assert.equal(scripts.length,2);
get('turnDelay').value=html.match(/id="turnDelay" type="range" min="1" max="16" value="(\d+)"/)[1];
vm.runInNewContext(scripts.join('\n'),{document:{getElementById:get}});
const plot=()=>get('turnPlot').innerHTML;
const path='examples/turns.svg';
if (process.argv.includes('--write')) fs.writeFileSync(path,plot()+'\n');
assert.equal(read(path),plot()+'\n');
const rows=read('examples/turns.csv').trim().split('\n').slice(1);
assert.equal(rows.length,496);
const seen=new Set();
for(const line of rows) {
  const [mask,d,t,...data]=line.split(',');
  assert.ok(get('turnMask').innerHTML.includes('<option>'+mask+'</option>'));
  get('turnMask').value=mask;
  get('turnMask').onchange();
  get('turnDelay').value=d;
  get('turnDelay').oninput();
  seen.add(mask+'/'+d);
  const svg=plot(), detail=get('turnDetail').textContent;
  assert.ok(svg.includes('Ready '+mask));
  assert.ok(detail.startsWith('Delay '+d+' ·'));
  assert.ok(detail.includes(+t<0?'Identical offers':'First different offer at clock '+t+'.'));
  const values=[...svg.matchAll(/<text [^>]*>([^<]*)<\/text>/g)].map(m=>m[1]).slice(-12);
  for(const i of [0,1]) {
    const [cycles,p,s,seq]=data.slice(i*4);
    assert.deepEqual(values.slice(6*i+1,6*i+6),[cycles,String(8*[...seq].filter(x=>x==='R').length),p,s,seq]);
  }
  const diff=data[4]-data[0];
  assert.ok(detail.includes(diff===0?'Equal runtime':(diff>0?'· rr saves ':'· rr-all saves ')+Math.abs(diff)+' clock'));
  assert.ok(!/NaN|undefined/.test(svg));
}
assert.equal(seen.size,496);
for(const [d,msg] of [[9,'rr-all saves 14'],[6,'Equal runtime'],[8,'rr saves 30']]) {
  get('turn'+d).onclick();
  assert.equal(get('turnMask').value,'00011');
  assert.ok(get('turnDetail').textContent.includes(msg));
}
console.log('496 turn comparisons and three presets checked');
