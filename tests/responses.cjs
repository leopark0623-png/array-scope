const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const {execFileSync} = require('node:child_process');
const page = fs.readFileSync('responses.html','utf8');
const element = ()=>({children:[],style:{},setAttribute(k,v){this[k]=v},
  set innerHTML(x){assert.equal(x,'');this.children=[]},
  get lastChild(){return this.children.at(-1)},
  appendChild(child){this.children.push(child)}});
const f = Object.fromEntries([...page.matchAll(/ id="(\w+)"/g)].map(m=>[m[1],element()]));
f.cases.textContent=page.split('type="application/json">')[1].split('</script>')[0];
const ctx=vm.createContext({document:{getElementById:id=>f[id],createElement:element}});
vm.runInContext(page.split('<script>')[1].split('</script>')[0],ctx);
const input=fs.readFileSync('examples/response-turn.txt');
const args=('--size 5 --banks 6 --bandwidth 2 --copy-width 4 --copy-order first --stage 7 '+
  '--resume 1 --order snake --recycle 1 --split-words 1 --trace 1 --read-ready 10000 --write-ready 100').split(' ');
let checked=0;
for(const mask of ['1','001']){
  f[mask==='1'?'open':'slow'].onclick();
  assert.equal(f.result.textContent,mask==='1'?'Serial saves 3 clocks':'Tie · same finish');
  for(const [i,mode] of ['serial','elastic'].entries()){
    const run=JSON.parse(execFileSync('build/arrayscope',[...args,'--response',mode,'--response-ready',mask],{input}));
    assert.equal(f['total'+i].textContent,run.stats.cycles+' clocks');
    const bar=f['bar'+i].children;
    for(const [t,e] of run.trace.entries()){
      f.clock.oninput({target:{value:String(t)}});
      assert.equal(bar[t].className,e.phase);
      const labels=f['info'+i].children.filter((_,j)=>j%2).map(x=>x.textContent);
      const r=e.response;
      assert.deepEqual(labels,[
        'T'+e.tile+' · '+e.phase+(e.step===-1?'':' / '+e.step),
        e.grants?e.grants.length+' lanes':'—',
        r?(r.ready?'Accept':'Hold')+' from '+r.issued:'—',
        e.valid?e.panel+' +'+e.offset+(e.ready?' accepted':' waiting'):'Idle',
        e.fill+' B'
      ]);
      checked++;
    }
  }
  f.end.onclick();f.next.onclick();
  assert.equal(f.clock.value,f.clock.max);
  assert.equal(f.info0.children[1].textContent,mask==='1'?'Complete':'T1 · store');
  f.bar1.children[0].onclick();f.prev.onclick();
  assert.equal(f.clock.value,0);
  f.issue.onclick();assert.equal(f.clock.value,mask==='1'?37:38);
  f.transfer.onclick();assert.equal(f.clock.value,50);
  f.demand.onclick();assert.equal(f.clock.value,140);
}
console.log('Compared '+checked+' response timeline clocks to C++');
