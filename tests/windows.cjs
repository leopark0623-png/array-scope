const fs=require('node:fs'),vm=require('node:vm'),assert=require('node:assert/strict');
const html=fs.readFileSync('windows.html','utf8'),ui={};
for(const [,id] of html.matchAll(/ id="([a-z]+)"/g))ui[id]={};
const buttons=Array.from({length:7},()=>({focus(){}}));
ui.bars.querySelectorAll=()=>buttons;
const ctx=vm.createContext({document:{getElementById:id=>ui[id]}});
for(const name of ['disturbance','windows'])
  vm.runInContext(fs.readFileSync('examples/'+name+'.js','utf8'),ctx);
vm.runInContext(html.split('<script>')[1].split('</script>')[0],ctx);
const {cases,waits}=vm.runInContext('study',ctx);
const rows=vm.runInContext('windows',ctx);
assert.equal(rows.length,330);
assert.equal(new Set(rows.map(r=>[...r.key,r.tick].join())).size,330);
assert.match(ui.math.innerHTML,/001 OR 101 = 101/);
assert.match(ui.outcome.textContent,/481 clocks. Selected 476/);
ui.b.onclick();assert.match(ui.math.innerHTML,/001 OR 001 = 001/);
assert.match(ui.outcome.textContent,/Selected 471/);
ui.wrong.onclick();assert.match(ui.outcome.textContent,/471 clocks. Selected 481/);
ui.slow.onclick();assert.match(ui.outcome.textContent,/Selected 481/);
assert.equal(ui.miss.textContent,'53 / 270');
let trials=0;
for(const cost of [0,1]){
  ui.cost.checked=!!cost;
  for(let g=3;g<=9;g++){
    buttons[g-3].onclick();
    let late=0,clean=0,saved=0,lost=0;
    for(const r of rows){
      const c=cases.find(c=>c.key.join()===r.key.join());
      const event=r.tick===null?null:c.events.find(e=>e[0]===r.tick);
      const total=event?event[4]:c.clocks;
      assert.equal(r.reset,event?event[2]:c.reset);
      const mask='001101'.repeat(3).slice(r.key[0],r.key[0]+12);
      const bits=[...mask].map((b,i)=>i===r.tick?0:Number(b));
      assert.equal(bits.join(''),r.samples);
      // Use positional weights rather than parsing the two bit strings.
      const index=[8,4,2].reduce((v,w,i)=>v+w*Math.max(bits[i],bits[i+g]),r.reset%2);
      const d=ctx.decide(r,g,cost);
      assert.equal(d.address,index);
      assert.equal(d.time,r.times[waits[index]+cost]);
      assert.equal(ctx.decide(r,0,0).time,total);
      if(g===6&&!cost)assert.equal(d.time,event?event[5]:c.clocks);
      if(event){
        late+=d.time>479;saved+=total>479&&d.time<=479;lost+=total<=479&&d.time>479;
      }else clean+=d.time>479;
      trials++;
    }
    assert.equal(ui.miss.textContent,late+' / 270');
    assert.equal(ui.clean.textContent,clean+' / 60');
    assert.equal(ui.change.textContent,saved+' / '+lost);
    assert.equal(late,[[43,27,45,12,38,32,51],[74,61,72,53,66,61,80]][cost][g-3]);
  }
}
for(let i=0;i<60;i++){
  ui.start.value=i;ui.start.onchange();
  assert.equal(ui.loss.value,'0');
  ui.loss.value=1;ui.loss.onchange();
  assert.equal((ui.bus.innerHTML.match(/ denied/g)||[]).length,1);
}
console.log('Checked',trials,'window decisions, 60 start menus and four presets');
