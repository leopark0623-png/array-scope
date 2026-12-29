const fs=require('node:fs'),vm=require('node:vm'),assert=require('node:assert/strict');
const html=fs.readFileSync(process.argv[2]||'cache-boundary.html','utf8');
assert.doesNotMatch(html,/<script src=/);
const nodes={};
for(const [,id] of html.matchAll(/ id="(\w+)"/g)){
  assert.ok(!nodes[id]);
  nodes[id]={children:[],replaceChildren(){this.children=[]},appendChild(n){this.children.push(n)}};
}
nodes.pick.value=html.match(/option value="(\w+)"/)[1];
nodes.cursor.value='3';
vm.runInNewContext(html.match(/<script>([\s\S]*?)<\/script>/)[1],
                   {document:{getElementById:id=>nodes[id],createElement:()=>({})}});
assert.equal(nodes.detail.textContent,'Clock 152 · clean advance · changed read B');
for(const [key,t,cycles,bytes,symbols] of [
  ['hidden',152,[202,202],[76,84],'+B'],['both',76,[86,88],[36,39],'+a'],
  ['single',38,[86,92],[36,48],'BA']]){
  nodes.pick.value=key;nodes.pick.onchange();
  assert.equal(nodes.normal.textContent,cycles[0]+' clocks');
  assert.equal(nodes.modified.textContent,cycles[1]+' clocks');
  assert.equal(nodes.bytes.textContent,bytes[0]+' bytes read');
  assert.equal(nodes.cost.textContent,bytes[1]+' bytes read');
  for(let i=0;i<11;i++){
    nodes.cursor.value=String(i);nodes.cursor.oninput();
    const cells=nodes.rows.children;
    assert.equal(cells.length,36);
    assert.equal(cells[16].textContent+cells[28].textContent,symbols);
    assert.doesNotMatch(nodes.detail.textContent,/undefined/);
    assert.equal(cells[i+1].textContent,String(t+i-3));
    for(const base of [1,13,25]){
      assert.ok(cells[base+i].className.includes('active'));
      assert.ok(cells[base+3].className.includes('first'));
    }
  }
  nodes.jump.onclick();
  assert.equal(nodes.cursor.value,3);
}
console.log('Verified 33 replay positions in a mock DOM');
