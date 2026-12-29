const fs=require('node:fs'),vm=require('node:vm'),assert=require('node:assert/strict');
const html=fs.readFileSync('lane-watch.html','utf8');
assert.doesNotMatch(html,/<script src=/);
const nodes={};
for(const [,id] of html.matchAll(/ id="(\w+)"/g)){
  assert.ok(!nodes[id]);nodes[id]={};
}
for(const [,id,opts] of html.matchAll(/<select id="(\w+)">(.+?)<\/select>/g)){
  nodes[id].values=Array.from(opts.matchAll(/<option(?: value="([^"]+)")?>([^<]+)/g),m=>m[1]||m[2]);
  nodes[id].value=nodes[id].values[0];
}
// A range input clamps values to the current bounds on assignment.
let position=0;
Object.defineProperty(nodes.clock,'value',{
  get(){return String(position)},
  set(v){position=Math.max(Number(this.min??0),Math.min(Number(this.max??100),Number(v)))}
});
const code=html.match(/<script>([\s\S]+?)<\/script>/)[1];
vm.runInNewContext(code,{document:{getElementById:id=>nodes[id]}});
const {mode,mask,skew,clock,prev,next,end,pins,rows,exact,runtime,route,fault,origin}=nodes;
assert.match(pins.textContent,/Clock 15 .*Expected \[12, 14\] → consumed \[14, 12\]/);
prev.onclick();
assert.match(pins.textContent,/\[12, …\]/);
end.onclick();
let cases=0,positions=0;
for(const kind of fault.values)for(const m of mode.values)for(const bits of mask.values)for(const s of skew.values){
  fault.value=kind;fault.onchange();
  const whole=kind==='route',probe=kind==='probe';
  mode.value=m;mode.onchange();mask.value=bits;mask.onchange();skew.value=s;skew.onchange();
  const first=m==='serial'?13:12;
  function accept(issue){
    let t=issue+1;
    while(bits[t%bits.length]==='0')t++;
    return t;
  }
  const second=accept(11)+Number(m==='serial');
  if(bits!=='0001')assert.equal(first,second);
  const later=accept(second)+Number(m==='serial'),last=accept(later);
  const pair=[second,s==='0'?later:second];
  assert.equal(Number(clock.min),second);
  assert.equal(Number(clock.max),last);
  assert.equal(exact.className,whole&&s==='0'?'alarm':'');
  assert.ok(runtime.innerHTML.includes('clocks'));
  assert.ok(pins.textContent.endsWith('consumed ['+(whole?[...pair].reverse():pair).join(', ')+']'));
  assert.equal(route.className,whole?'alarm':'');
  assert.equal(runtime.className,probe?'alarm':'');
  assert.ok(origin.textContent.includes(whole?'→ [A1, A0]':'→ [A0, A1]'));
  assert.ok(origin.textContent.endsWith(probe?'→ [2, 1]':'→ [1, 1]'));
  assert.ok(runtime.innerHTML.includes(probe?'3 to 4':'equal 3'));
  assert.ok(end.disabled&&next.disabled);
  clock.value=second;clock.oninput();
  assert.ok(prev.disabled);
  for(let t=second;t<=last;t++){
    assert.equal(Number(clock.value),t);
    assert.ok(rows.innerHTML.includes('class="focus"><td>'+t+'</td>'));
    if(t<last){
      assert.ok(pins.textContent.endsWith('['+pair.map(i=>accept(i)<=t?i:'…').join(', ')+']'));
      assert.ok(!origin.textContent.includes('→'));
      next.onclick();
    }
    positions++;
  }
  cases++;
}
assert.equal(cases,36);
console.log('Mock DOM verified',cases,'replays and',positions,'clock positions');
