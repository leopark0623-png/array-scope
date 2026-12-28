const fs=require('node:fs'),vm=require('node:vm'),assert=require('node:assert/strict');
const html=fs.readFileSync('tile-origin.html','utf8');
const nodes={};
for(const [,id] of html.matchAll(/ id="(\w+)"/g)){
  assert(!nodes[id]);
  nodes[id]={setAttribute(k,v){this[k]=v}};
}
const ctx=vm.createContext({document:{getElementById:id=>nodes[id]}});
vm.runInContext(fs.readFileSync(html.match(/<script src="([^"]+)"/)[1],'utf8'),ctx);
vm.runInContext(html.split('<script>')[1].split('</script>')[0],ctx);
const {summary}=JSON.parse(JSON.stringify(vm.runInContext('tileData',ctx)));
const count=()=>nodes.list.innerHTML.split('<li>').length-1;
assert.equal(count(),6);
nodes.binary.onclick();
nodes.flip.onclick();
assert.equal(count(),4);
nodes.protected.onclick();
assert.equal(count(),1);
nodes.abort.onclick();
assert.match(nodes.list.innerHTML,/cancelled.*clock 14/);
nodes.tail.onclick();
assert.match(nodes.list.innerHTML,/\(13,10\)/);
for(const m of ['raw','binary','protected']){
  nodes[m].onclick();
  const groups=new Map();
  let total=0;
  for(let i=0;i<14;i++){
    nodes.attempt.value=String(i);
    nodes.attempt.onchange();
    for(let j=0;j<=nodes.pick.max;j++){
      nodes.pick.value=j;
      nodes.pick.oninput();
      const key=nodes.bytes.value;
      const cause=nodes.truth.textContent.split('Simulator · ')[1];
      assert(nodes.list.innerHTML.includes('<li>'+cause+'</li>'));
      if(!groups.has(key))groups.set(key,{expected:count(),seen:0});
      const g=groups.get(key);
      assert.equal(count(),g.expected);
      g.seen++;
      total++;
    }
  }
  assert.equal(total,5136);
  let unique=0;
  for(const g of groups.values()){
    assert.equal(g.seen,g.expected);
    if(g.seen===1)unique++;
  }
  const s=summary[m];
  assert.equal(unique,s.clean+s.write+s.recorder);
  assert(html.includes('id="'+m+'"')&&html.includes('<strong>'+unique.toLocaleString('en-US')+'</strong>'));
  console.log(m,unique,total);
}
nodes.pair.onclick();
nodes.pick.value=0;
nodes.pick.oninput();
assert.match(nodes.bytes.value,/^19 /);
nodes.bytes.value=nodes.bytes.value.replace(/^19/,'1a');
nodes.decode.onclick();
assert.match(nodes.list.innerHTML,/Attempt 4 .*bit 2 flipped/);
for(const s of ['00 '.repeat(16),'00 '.repeat(14),'FF '.repeat(14)+'xx','<b>']){
  nodes.bytes.value=s;
  nodes.decode.onclick();
  assert.equal(nodes.status.textContent,'Invalid bytes');
  assert.equal(count(),0);
  assert(!nodes.matrix.innerHTML.includes('hit'));
}
nodes.bytes.value='ff '.repeat(15);
nodes.decode.onclick();
assert.equal(nodes.status.textContent,'Unexplained');
