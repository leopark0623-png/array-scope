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
nodes.reads.value='101';nodes.writes.value='10';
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
for(const [id,value] of [['reads','101'],['writes','10']]){
  const options=html.split('id="'+id+'">')[1].split('</select>')[0];
  assert.ok(options.includes('value="'+value+'" selected'));
}
assert.equal(nodes.delta.textContent,'Eager 27 clocks · Skip 25 clocks · Skip saves 2 clocks');
nodes.flip.onclick();
assert.equal(nodes.delta.textContent,'Eager 26 clocks · Skip 28 clocks · Eager saves 2 clocks');
const masks=['1','01','10','001','010','011','100','101','110'];
let positions=0,wins=0,ties=0;
for(const read of masks)for(const write of masks){
  nodes.reads.value=read;nodes.writes.value=write;nodes.reads.onchange();
  const [,a,b]=nodes.delta.textContent.match(/Eager (\d+) clocks · Skip (\d+) clocks/);
  wins+=Number(b)<Number(a);
  ties+=a===b;
  assert.equal(Number(nodes.position.max),Math.max(a,b)-1);
  const start=Number(nodes.position.value);
  for(let i=0;i<Math.max(a,b);i++){
    nodes.position.value=String(i);nodes.position.oninput();
    assert.ok(nodes.explain.textContent.startsWith('Clock '+i+' ·'));
    assert.doesNotMatch(nodes.explain.textContent,/undefined/);
    const cells=nodes.compare.children;
    assert.equal(cells.length,30);
    const active=cells.filter(x=>x.className?.includes('active'));
    assert.equal(active.length,3);
    assert.equal(active[0].textContent,String(i));
    for(const [j,length] of [[1,a],[2,b]]){
      const c=active[j].textContent;
      if(i>=Number(length))assert.equal(c,'–');
      else if(c!=='·'){
        const mask=c.toUpperCase()==='C'?write:read;
        assert.equal(c===c.toUpperCase(),mask[i%mask.length]==='1');
      }
    }
    positions++;
  }
  if(!nodes.focusRead.disabled){
    nodes.focusRead.onclick();
    assert.equal(Number(nodes.position.value),start);
  }
}
assert.deepEqual([wins,ties],[1,69]);
console.log('Checked',positions,'clock selections across 81 mask pairs');
