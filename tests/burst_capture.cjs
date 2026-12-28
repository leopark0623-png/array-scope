const assert=require('node:assert/strict');
const fs=require('node:fs');
const vm=require('node:vm');
const html=fs.readFileSync('sample-gap.html','utf8');
const nodes={};
for(const [,id] of html.matchAll(/ id="(\w+)"/g)) nodes[id]={value:0};
for(const id of ['drop','repeat','collision']){
  nodes[id].value=html.match(new RegExp('id="'+id+'"[^>]*value="(\\d+)"'))[1];
}
nodes.spacing.value='auto';
const ctx=vm.createContext({document:{getElementById:id=>nodes[id]}});
vm.runInContext(fs.readFileSync('examples/sample_gap.js','utf8'),ctx);
vm.runInContext(html.split('<script>')[1].split('</script>')[0],ctx);
const {collisions,source}=vm.runInContext('({collisions,source})',ctx);
assert.equal(collisions.length,507);
const seen=new Set();
function replay([d,r]){
  const ids=[];
  for(let i=0;i<source.length;i++){
    if(i>=d&&i<d+3) continue;
    ids.push(i);
    if(i===r) ids.push(i);
  }
  assert.equal(ids.length,126);
  return ids;
}
for(const [a,b] of collisions){
  const key=JSON.stringify(replay(a).map(i=>source[i]));
  assert.equal(key,JSON.stringify(replay(b).map(i=>source[i])));
  assert(!seen.has(key));
  seen.add(key);
}
for(const [spacing,size,left] of [['0',0,1014],['16',7,1014],['8',15,242],['4',31,0],['auto',24,0]]){
  nodes.spacing.value=spacing;
  nodes.spacing.oninput();
  assert.equal(nodes.cost.textContent,size*3);
  assert.equal(nodes.left.textContent,left);
  const cuts=ctx.cutPlan(source.map(JSON.stringify),spacing);
  let unresolved=0;
  collisions.forEach(([a,b],i)=>{
    nodes.collision.value=i+1;
    nodes.collision.oninput();
    const counts=[replay(a),replay(b)].map(ids=>cuts.map(c=>ids.filter(id=>id<c).length));
    const j=counts[0].findIndex((v,k)=>counts[1][k]!==v);
    if(j<0) unresolved+=2;
    assert.equal(nodes.boundary.textContent,j<0?'Final rows':'Rows before '+cuts[j]);
    const cells=[...nodes.histories.innerHTML.matchAll(/<td class="[^"]*">(\d+)<\/td>/g)];
    assert.deepEqual(cells.map(m=>+m[1]),counts.map(c=>j<0?126:c[j]));
  });
  assert.equal(unresolved,left);
}
console.log('507 distinct collisions × 5 count plans checked by direct row replay');
