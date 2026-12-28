const fs=require('node:fs'),vm=require('node:vm'),assert=require('node:assert/strict');
const html=fs.readFileSync(process.argv[2]||'flight.html','utf8');
if(process.argv[2]) assert.ok(!html.includes('<script src='));
function element(){
  return {children:[],appendChild(n){this.children.push(n)},replaceChildren(){this.children=[];this.textContent=''}};
}
const nodes={};
for(const [,id] of html.matchAll(/ id="(\w+)"/g)){
  assert.ok(!nodes[id]); nodes[id]=element();
}
nodes.choice.value=html.match(/<option value="(\d+)"/)[1];
nodes.time.value=html.match(/id="time"[^>]+value="(\d+)"/)[1];
const ctx=vm.createContext({document:{getElementById:id=>nodes[id],createElement:element}});
for(const [,src,code] of html.matchAll(/<script(?: src="([^"]+)")?>([\s\S]*?)<\/script>/g))
  vm.runInContext(src?fs.readFileSync(src,'utf8'):code,ctx);
assert.equal(nodes.audit.textContent,'6059 → 6060');
assert.match(nodes.gap.textContent,/^\+37 /);
assert.equal(nodes.registers.children[0].className,'changed');
for(const key of ['1','2','0']){
  nodes.choice.value=key;
  nodes.choice.onchange();
  nodes.jump.onclick();
  assert.equal(nodes.audit.textContent,'6059 → '+({0:6059,1:6060,2:6316})[key]);
  assert.equal(nodes.cost.textContent,key==='1'?'2,872 bits':'1,872 bits');
  if(key==='2')assert.match(nodes.note.textContent,/257/);
  nodes.prev.onclick();
  assert.equal(nodes.clock.textContent,'Clock 331 / 484');
  nodes.next.onclick();
  assert.equal(nodes.clock.textContent,'Clock 368 / 484');
  let held=0;
  for(let i=0;i<52;i++){
    nodes.time.value=String(i); nodes.time.oninput();
    assert.equal(nodes.strip.children.length,52);
    assert.match(nodes.strip.children[i].className,/selected/);
    assert.equal(nodes.registers.children.length,key==='1'&&i>=38&&i<=42?4:0);
    assert.equal(nodes.gold.textContent!==nodes.actual.textContent,key==='1'&&i===40);
    assert.equal(nodes.prev.disabled,i===0);assert.equal(nodes.next.disabled,i===51);
    if(nodes.tag.textContent.includes('Hold')) held++;
  }
  assert.equal(held,10);
}
console.log('Verified 156 recorder views and tile-boundary navigation');
