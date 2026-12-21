const fs=require('node:fs'),vm=require('node:vm'),assert=require('node:assert/strict');
const html=fs.readFileSync('ports.html','utf8'),ui={};
for(const [,id] of html.matchAll(/ id="([a-z]+)"/g))ui[id]={setAttribute(k,v){this[k]=v},focus(){}};
const ctx=vm.createContext({document:{getElementById:id=>ui[id]}});
for(const name of ['ports','lookup'])vm.runInContext(fs.readFileSync('examples/'+name+'.js','utf8'),ctx);
vm.runInContext(html.split('<script>')[1].split('</script>')[0],ctx);
const {data,labels}=vm.runInContext('ports',ctx),prior=vm.runInContext('lookup',ctx);
assert.deepEqual(labels,prior.labels);
let count=0;
for(const [id,mask,misses,base] of [
  ['burst','000111',[677,425,420,633],[32,24,24,30]],
  ['long','00001111',[977,242,155],[53,10,4]],
  ['fit','001101',[113,16,0],[0,0,0]]
]){
  ui[id].onclick();
  const {rows,example}=data[mask];
  assert.equal(rows.length,mask.length*10);
  const totals=Array(misses.length).fill(0),clean=Array(misses.length).fill(0);
  let saved=0,lost=0;
  for(const [i,[reset,addr,events]] of rows.entries()){
    assert.equal(events.length,18);
    assert.equal(addr%2,reset%2);
    ui.start.value=i;ui.start.onchange();
    for(const [j,event] of events.entries()){
      const times=Array.from(event).filter((_,k)=>k!==3);
      assert.equal(times.length,totals.length);
      if(prior.data[mask]){
        const [,cut,noLoss,loss]=prior.data[mask][i];
        assert.equal(reset,cut);
        assert.equal(event[0],(j?loss[j-1]:noLoss)[3]);
      }
      if(event.length===5)assert.ok(event[4]<=event[0]);
      times.forEach((t,k)=>{
        assert.equal((t+i%5)%5,0);
        if(t>479)(j?totals:clean)[k]++;
      });
      if(!j)continue;
      if(event[0]>479&&event[1]<=479)saved++;
      if(event[0]<=479&&event[1]>479)lost++;
      ui.beat.value=j-1;ui.beat.onchange();
      const shown=Array.from(ui.detail.innerHTML.matchAll(/<td class="(good|late)">(\d+)<\/td>/g),m=>{
        assert.equal(m[1],+m[2]>479?'late':'good');return +m[2];
      });
      assert.deepEqual(shown,times.flatMap((v,k)=>[events[0][k===3?4:k],v]));
      assert.ok(ui.meta.textContent.includes('· '+event[3]+' simultaneous'));
      count++;
    }
  }
  assert.deepEqual(totals,misses);assert.deepEqual(clean,base);
  assert.equal(ui.score.textContent,saved+' saved · '+lost+' newly late');
  assert.deepEqual(Array.from(ui.bars.innerHTML.matchAll(/<strong>(\d+) \/ (\d+)/g),
    m=>[+m[1],+m[2]]),misses.map(v=>[v,rows.length*17]));
  ui.jump.onclick();
  const [i,j,times,strips]=example;
  assert.equal(ui.start.value,i);assert.equal(ui.beat.value,j-1);
  assert.ok(rows[i][2][j][0]>479&&rows[i][2][j][1]<=479);
  assert.equal(strips[1][3][1][4],1);
  assert.deepEqual(strips[0][3][0],strips[1][3][0]);
  for(const [n,strip] of strips.entries()){
    assert.equal(strip.length,9);
    assert.deepEqual(strip[3][0].slice(0,3),labels[j-1]);
    assert.equal(strip[3][0][4],0);
    assert.ok(ui.strips.innerHTML.includes('class="mark">'+times[n]+'<'));
    for(let k=0;k<8;k++)for(let lane=0;lane<2;lane++){
      const beat=strip[k][lane];
      if(beat&&!beat[4])assert.deepEqual(beat.slice(0,4),strip[k+1][lane].slice(0,4));
    }
  }
}
assert.equal(count,3400);
console.log('Verified 3,400 matched selections, clean starts, three independent holds and deadlines');
