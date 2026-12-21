const fs=require('node:fs'),vm=require('node:vm'),assert=require('node:assert/strict');
const html=fs.readFileSync('arbitration.html','utf8'),ui={};
for(const [,id] of html.matchAll(/ id="([a-z]+)"/g))ui[id]={};
const ctx=vm.createContext({document:{getElementById:id=>ui[id]}});
for(const path of ['examples/arb_data.js','arb.js'])vm.runInContext(fs.readFileSync(path,'utf8'),ctx);
vm.runInContext(html.split('<script>')[1].split('</script>')[0],ctx);
const {data,labels}=vm.runInContext('study',ctx);
const audit=process.argv.includes('--audit');
let trials=0,checked=0,guaranteed=0;
const rotations=new Set(),gaps=new Map();
for(const [mask,fixture] of Object.entries(data)){
  assert.equal(mask.replaceAll('0','').length*2,mask.length);
  const rows=audit?JSON.parse(fs.readFileSync('build/arb-'+mask+'.json','utf8')):null;
  for(let r=0;r<mask.length;r++){
    const p=mask.slice(r)+mask.slice(0,r);
    assert.ok(!rotations.has(p));rotations.add(p);
  }
  const late=[0,0,0],clean=[0,0,0];
  let different=0;
  const proof=fixture.slots.every(([a,b])=>a>=b);
  if(proof)guaranteed++;
  assert.equal(fixture.starts.length,mask.length*10);
  ui.mask.value=mask;ui.mask.onchange();
  for(let i=0;i<fixture.starts.length;i++){
    for(let j=-1;j<labels.length;j++){
      const records=['shared','split','priority'].map((mode,m)=>{
        const {trace,record}=ctx.retry(mask,i,j,mode);
        if(audit)assert.deepEqual([...record],rows[i].events[j+1][m],mask+' '+i+' '+j+' '+mode);
        assert.equal((record[0]+i%5)%5,0);
        if(record[0]>479)(j<0?clean:late)[m]++;
        if(m!==1)assert.equal(record[3],0);
        if(j>=0)assert.ok(record[2]>record[1]&&record[1]>=0);
        if(m===2){
          for(const [k,f] of trace.entries()){
            if(f.status==='go')assert.ok(!f.write);
            if(f.input>=0&&f.status!=='go')assert.equal(trace[k+1].input,f.input);
            if(f.output>=0&&!f.write)assert.equal(trace[k+1].output,f.output);
          }
        }
        checked++;
        return record;
      });
      const gap=records[2][0]-records[1][0];
      gaps.set(gap,(gaps.get(gap)||0)+1);
      if(gap)different++;
      trials++;
    }
  }
  assert.deepEqual(late,[...fixture.late]);assert.deepEqual(clean,[...fixture.clean]);
  assert.equal(different,fixture.different);if(proof)assert.equal(different,0);
}
assert.equal(rotations.size,88);assert.equal(guaranteed,7);
assert.deepEqual(gaps,new Map([[0,15654],[5,186]]));
assert.equal(trials,15840);assert.equal(checked,47520);
ui.lock.onclick();
assert.equal(ui.clock.value,333);assert.match(ui.caption.textContent,/deferred/);
ui.next.onclick();assert.equal(ui.clock.value,335);
ui.back.onclick();assert.equal(ui.clock.value,334);ui.forward.onclick();
ui.release.onclick();assert.equal(ui.clock.value,365);assert.match(ui.caption.textContent,/accepted/);
ui.free.onclick();assert.equal(ui.next.disabled,true);
ui.burst.onclick();assert.equal(ui.clock.value,335);ui.release.onclick();assert.equal(ui.clock.value,339);
ui.rare.onclick();assert.equal(ui.clock.value,433);ui.release.onclick();assert.equal(ui.clock.value,441);
assert.match(ui.results.innerHTML,/472/);assert.match(ui.results.innerHTML,/467/);
console.log('Verified',checked,'schedules across',rotations.size,'read rotations',audit?'against C++ records':'against frozen totals');
for(const [mode,tick] of [[0,436],[1,432],[2,433]]){
  ui.mode.value=mode;ui.mode.onchange();
  assert.equal(ui.clock.value,tick);
  assert.match(ui.lanes.innerHTML,/deny current/);
  ui.clock.value=ui.clock.min;ui.clock.oninput();ui.back.onclick();
  assert.equal(ui.clock.value,ui.clock.min);
  ui.clock.value=ui.clock.max;ui.clock.oninput();ui.forward.onclick();
  assert.equal(ui.clock.value,ui.clock.max);
}
if(process.argv.includes('--edges')){
  const seen=new Set();
  let clocks=0;
  for(const line of fs.readFileSync('build/arb-edges.jsonl','utf8').trim().split('\n')){
    const [mask,i,j,m,edges]=JSON.parse(line);
    const key=[mask,i,j,m].join('/');
    assert.ok(!seen.has(key));seen.add(key);
    const {trace}=ctx.retry(mask,i,j,['shared','split','priority'][m]);
    assert.equal(trace.length,edges.length,key);
    for(const [k,f] of trace.entries()){
      const phase=['mac','stall'].includes(edges[k][2])?'mesh':edges[k][2];
      const actual=[f.t,f.tile,f.phase,f.input<0?null:[...labels[f.input]],
                    f.status==='go',f.status==='lost',f.output,f.write];
      edges[k][2]=phase;
      assert.deepEqual(actual,edges[k],key+' clock '+f.t);
      clocks++;
    }
  }
  for(const [mask,d] of Object.entries(data)){
    for(let i=0;i<d.starts.length;i++){
      for(let m=0;m<3;m++)assert.ok(seen.has([mask,i,i%18-1,m].join('/')));
    }
  }
  console.log('Compared',clocks,'retry edges across',seen.size,'C++ traces');
}
