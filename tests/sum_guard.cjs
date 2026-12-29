const fs=require('node:fs'),vm=require('node:vm'),assert=require('node:assert/strict');
const html=fs.readFileSync(process.argv[2]||'sum-guard.html','utf8');
assert.ok(!html.includes('<script src='));
function element(){
  return {children:[],appendChild(n){this.children.push(n)},replaceChildren(){this.children=[]}};
}
const nodes={};
for(const [,id] of html.matchAll(/ id="(\w+)"/g)){
  assert.ok(!nodes[id]); nodes[id]=element();
}
for(const id of ['a','b','mode','delta']){
  nodes[id].value=html.split('id="'+id+'"')[1].match(/value="(\d+)"/)[1];
}
const ctx=vm.createContext({document:{getElementById:id=>nodes[id],createElement:element}});
vm.runInContext(html.match(/<script>([\s\S]*?)<\/script>/)[1],ctx);
assert.equal(nodes.delta.value,'257');
assert.match(nodes.verdict.textContent,/Missed/);
for(const delta of [0,1,257,514,3341,67591,878683]){
  nodes.delta.value=String(delta);nodes.delta.onchange();
  assert.equal(nodes.cards.children.length,3);
  [257,3341,67591].forEach((period,i)=>{
    const card=nodes.cards.children[i], hit=delta%period!==0;
    assert.equal(card.className,delta===0?'idle':hit?'hit':'miss');
    const cost=52*(i===2?41:36)+(hit?1000:0);
    assert.equal(card.children[2].textContent,cost.toLocaleString('en-US')+' payload bits');
  });
}
for(const mode of [0,1,2]){
  nodes.mode.value=String(mode);nodes.mode.onchange();
  let missed=0;
  for(let i=0;i<256;i++){
    nodes.a.value=String(i);nodes.a.oninput();
    assert.equal(nodes.mesh.children.length,256);
    nodes.mesh.children.forEach((cell,j)=>{
      const blind=mode===0||(mode===1&&(j-i)%12===0);
      assert.equal(cell.className.split(' ')[0],i===j?'source':blind?'blind':'caught');
      if(i<j&&blind) missed++;
    });
  }
  assert.equal(nodes.bar.value,4*(32640-missed));
  nodes.b.value='255';nodes.b.oninput();
  assert.match(nodes.verdict.textContent,/distinct/);
  nodes.repeat.onclick();
  assert.equal(nodes.verdict.textContent.startsWith('Caught'),mode===2);
}
console.log('Checked 21 trigger cards and 196608 cell states');
