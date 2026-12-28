const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const html = fs.readFileSync('sample-gap.html','utf8');
const nodes = {};
for (const [,id] of html.matchAll(/ id="(\w+)"/g)) {
  assert.ok(!nodes[id]);
  nodes[id]={value:0};
}
Object.assign(nodes.drop,{value:5});
Object.assign(nodes.repeat,{value:10});
nodes.collision.value=1;
nodes.spacing.value='auto';
const ctx=vm.createContext({document:{getElementById:id=>nodes[id]}});
vm.runInContext(fs.readFileSync(html.match(/<script src="([^"]+)"/)[1],'utf8'),ctx);
vm.runInContext(html.split('<script>')[1].split('</script>')[0],ctx);
const {tables,results}=vm.runInContext('({tables,results})',ctx);
for (const [bits,{codes,groups}] of tables.entries()){
  const bins=[0,0,0];
  const seen=new Set();
  for(const [key,pairs] of groups) {
    bins[key===codes?0:pairs.length>1?1:2]+=pairs.length;
    for(const [d,r] of pairs){
      assert.notEqual(d,r);
      seen.add(d*128+r);
      for(let i=0;i<128;i++) assert.equal(codes[ctx.rowAt(i,d,r)],key[i]);
    }
  }
  assert.equal(seen.size,16256);
  assert.deepEqual(bins,[...results[bits]]);
  nodes.bits.value=bits;
  nodes.hold.onclick();
  assert.equal(nodes.number.textContent,['1,628','2','1'][bits]);
  assert.equal(nodes.sample.textContent,bits?5:'None');
  assert.equal(nodes.fire.textContent,'None');
  nodes.cross.onclick();
  assert.equal(nodes.sample.textContent,bits?5:14);
  assert.equal(nodes.fire.textContent,14);
  nodes.back.onclick();
  assert.equal(nodes.fire.textContent,15);
  ctx.preset(0,127);
  assert.equal(nodes.rows.innerHTML.split('<tr>').length,129);
  ctx.preset(127,0);
  assert.equal(nodes.fire.textContent,15);
  ctx.preset(0,0);
  assert.equal(nodes.report.hidden,true);
  nodes.hold.onclick();
  assert.equal(nodes.report.hidden,false);
}
console.log('48,768 injected pairs, all rendered source indices, presets and boundaries agree');
