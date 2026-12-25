'use strict';
const fs=require('node:fs'),vm=require('node:vm'),assert=require('node:assert/strict');
const read=p=>fs.readFileSync(p,'utf8');
const html=read('return-lane.html');
const nodes=new Map([...html.matchAll(/ id="(diag\w+)"/g)].map(m=>[m[1],{}]));
const get=id=>nodes.get(id);
const options=id=>html.split('id="diag'+id+'">')[1].split('</select>')[0]
  .split('<option value="').slice(1).map(s=>s.split('"')[0]);
const keys=options('Case'),modes=options('Mode');
assert.deepEqual(keys,['reset','drop','good']);
assert.deepEqual(modes,['bus','slot','reset','both']);
const c=get('diagCase'),m=get('diagMode');
c.value=keys[0];m.value=modes[0];
const scripts=[...html.matchAll(/<script src="(examples\/diagnose[^"]*)"/g)].map(m=>read(m[1]));
assert.equal(scripts.length,2);
vm.runInNewContext(scripts.join('\n'),{document:{getElementById:get}});
const plot=()=>get('diagPlot').innerHTML;
assert.match(plot(),/AMBIGUOUS/);
for(const key of keys){
  c.value=key;c.onchange();
  const job=JSON.parse(read('examples/diagnose-'+key+'.json'));
  for(const mode of modes){
    m.value=mode;m.onchange();
    const wait=mode==='reset'||mode==='both',slot=mode==='slot'||mode==='both';
    const ok=key==='good';
    assert.equal((plot().match(/>Hidden</g)||[]).length,2-Number(wait)-Number(slot));
    assert.ok(plot().includes(job.cycles+' clocks'));
    assert.ok(plot().includes(ok?'CONSISTENT':wait?'ISOLATED':'AMBIGUOUS'));
    assert.equal(plot().includes('Missed clear at 65'),!ok&&(!wait||key==='reset'));
    assert.equal(plot().includes('Dropped swap at 129'),!ok&&(!wait||key==='drop'));
    assert.equal(plot().includes('>W8<'),slot&&!ok);
    assert.equal(plot().includes('>R · memory<'),!ok);
    if(wait) assert.ok(plot().includes('>'+job.probes.find(r=>r[0]===65)[1]+'<'));
    const t=wait&&key==='reset'?65:slot?129:141;
    assert.ok(get('diagInfo').textContent.includes(ok?'control agrees':'clock '+t+'.'));
    if(key==='reset'&&mode==='both'){
      const file='examples/diagnose.svg';
      if(process.argv.includes('--write')) fs.writeFileSync(file,plot()+'\n');
      assert.equal(read(file),plot()+'\n');
    }
  }
}
get('diagSwap').onclick();assert.equal(c.value,'reset');
get('diagSwap').onclick();assert.equal(c.value,'drop');
assert.match(plot(),/Capture B/);
console.log('Verified 12 capture and signal combinations, swap control and SVG snapshot.');
