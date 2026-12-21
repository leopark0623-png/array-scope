const assert=require('node:assert/strict');
const fs=require('node:fs');
const vm=require('node:vm');
const {execFileSync}=require('node:child_process');
const page=fs.readFileSync('late.html','utf8');
const fields={};
const element=()=>({children:[],setAttribute(k,v){this[k]=v},
  set innerHTML(v){assert.equal(v,'');this.children=[]},
  set id(v){fields[v]=this},appendChild(b){this.children.push(b)}});
for(const match of page.matchAll(/ id="(\w+)"/g))fields[match[1]]=element();
const ctx=vm.createContext({document:{getElementById:id=>fields[id],createElement:element}});
vm.runInContext(page.split('<script>')[1].split('</script>')[0],ctx);
const lines=fs.readFileSync('examples/late.csv','utf8').trim().split('\n').slice(1);
assert.equal(lines.length,960);
const seen=new Set();
let clocks=0;
for(const line of lines){
  const [a,b,mask,...stats]=line.split(',');
  seen.add([a,b,mask].join());
  for(let bits=0;bits<3;bits++){
    const run=ctx.replay(bits,+a,+b,mask);
    assert.deepEqual([run.finish,run.quiet,run.peak,run.waits,run.dropped],stats.slice(5*bits,5*bits+5).map(Number));
    const input='1 1 1 1 '+bits+' 3 '+mask+' -1 '+a+' 2 3 1 '+b+' -1 7 3 2 5 7';
    const compiled=JSON.parse(execFileSync('build/late',{input}));
    assert.equal(compiled.trace.length,run.trace.length);
    run.trace.forEach((e,t)=>{
      const w=compiled.trace[t];
      assert.deepEqual([e.job,e.issue,e.head?e.head.t:-1,e.head?e.head.tag:-1,e.action,e.guard,e.live],
        [w.epoch,w.issue===0,w.offer,w.tag,w.action,!!w.guard,w.live]);
      assert.equal(w.cells[0][4],t<run.finish?0:35);
      clocks++;
    });
  }
}
assert.equal(seen.size,960);
for(const [key,t] of [['loss',11],['tail',7],['wrap',4],['gain',6]]){
  fields[key].onclick();
  assert.equal(fields.clock.value,t);
  fields.next.onclick();fields.back.onclick();
  assert.equal(fields.clock.value,t);
  if(key==='wrap')assert.match(fields.info1.textContent,/wait for tag reuse/);
}
console.log('Compared '+clocks+' late response clocks across 2,880 schedules');
