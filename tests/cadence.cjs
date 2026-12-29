const fs=require('node:fs'),vm=require('node:vm'),assert=require('node:assert/strict');
const html=fs.readFileSync(process.argv[2]||'cadence.html','utf8');
assert.doesNotMatch(html,/<script src=/);
function element(){
  return {children:[],appendChild(n){this.children.push(n)},replaceChildren(){this.children=[]}};
}
const d={};
for(const [,id] of html.matchAll(/ id="(\w+)"/g)){
  assert.ok(!d[id]);d[id]=element();
}
for(const [,id,opts] of html.matchAll(/<select id="(\w+)">([\s\S]*?)<\/select>/g)){
  d[id].value=(opts.match(/value="(-?\d+)" selected/)||opts.match(/value="(-?\d+)"/))[1];
}
const ctx=vm.createContext({document:{getElementById:id=>d[id],createElement:element}});
vm.runInContext(html.match(/<script>([\s\S]*?)<\/script>/)[1],ctx);
assert.match(d.detail.textContent,/Clock 3 · expected advance · observed hold/);
assert.equal(vm.runInContext('trials.length',ctx),16);
for(const k of [3,4])for(const reset of [-1,4])for(let mode=0;mode<=3;mode++){
  for(const [id,value] of Object.entries({k,reset,mode})){
    d[id].value=String(value);d[id].onchange();
  }
  const first=mode===0?null:mode===1?3:reset===4?9:4;
  assert.equal(d.jump.disabled,!mode);
  assert.equal(d.summary.textContent,mode?'First difference at clock '+first:'All clocks match');
  assert.ok(d.score.textContent.includes('= '+(k===3?32:60)+' · arithmetic alarm off'));
  const schedule=slot=>{
    const wave=Array(k).fill('+');
    if(slot<4)wave.splice(slot,0,'H');
    const run=['A','B',...wave,'C'];
    return reset<0?run:[...run.slice(0,4),'R',...run];
  };
  const expected=schedule(2),actual=schedule([2,1,3,4][mode]);
  assert.equal(d.cursor.max,expected.length-1);
  d.cursor.value=0;d.cursor.oninput();
  assert.ok(d.prev.disabled);
  for(let t=0;t<expected.length;t++){
    const rows=d.rows.children;
    assert.equal(rows.length,3);
    assert.equal(rows[1].children[t+1].textContent,expected[t]);
    assert.equal(rows[2].children[t+1].textContent,actual[t]||'–');
    for(const row of rows){
      assert.ok(row.children[t+1].className.includes('active'));
      assert.equal(row.children[t+1].className.includes('fault'),t===first);
    }
    if(t<d.cursor.max)d.next.onclick();
  }
  assert.ok(d.next.disabled);
  d.prev.onclick();assert.equal(d.cursor.value,d.cursor.max-1);
  if(mode){d.jump.onclick();assert.equal(d.cursor.value,first)}
}
console.log('Verified 16 timing replays and clock controls in a mock DOM');
