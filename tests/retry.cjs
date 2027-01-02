const fs = require('node:fs');
const assert = require('node:assert/strict');
const vm = require('node:vm');
const html = fs.readFileSync(__dirname+'/../bounded-search.html','utf8');
const nodes = {};
for(const [,id] of html.matchAll(/ id="(\w+)"/g)){
  assert(!nodes[id]);
  nodes[id]={style:{},replaceChildren(...options){this.options=options}};
}
nodes.dataset.textContent=html.split('id="dataset">')[1].split('</script>')[0];
nodes.retryData.textContent=html.split('id="retryData" type="application/json">')[1].split('</script>')[0];
nodes.group.value='Shifted';
const context=vm.createContext({document:{getElementById:id=>nodes[id]},
                               Option:function(label,value){this.label=label;this.value=value}});
for(const [,code] of html.matchAll(/<script>([\s\S]*?)<\/script>/g)) vm.runInContext(code,context);
assert.equal(nodes.smart.textContent,'658');
assert.equal(nodes.witness.options.length,3);
let count=0;
for(const [i,limit,last,normal,gain] of [[0,532,-1,714,0],[1,532,147,674,16],[2,723,432,946,16]]){
  nodes.witness.value=String(i);
  nodes.witness.onchange();
  assert.equal(Number(nodes.arrival.max),limit);
  assert.equal(nodes.edge.disabled,last<0);
  nodes.edge.onclick();
  if(last>=0) assert.equal(Number(nodes.arrival.value),last);
  for(let t=0;t<=limit;t++){
    nodes.arrival.value=String(t);
    nodes.arrival.oninput();
    assert.equal(nodes.time.textContent,String(t));
    assert.equal(nodes.one.textContent,String(normal));
    for(const id of ['all','smart']) assert.equal(Number(nodes[id].textContent),normal-(t<=last?gain:0));
    count++;
  }
}
assert.equal(nodes.verdict.textContent,'Arm edge 236 · 8 clocks later than baseline.');
console.log(count+' release positions and both replay panels passed in a mock DOM');
