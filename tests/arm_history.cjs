const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const html = fs.readFileSync(__dirname+'/../arm-history.html','utf8');
const nodes = {};
for (const [,id] of html.matchAll(/ id="(\w+)"/g)) {
  assert(!nodes[id]);
  nodes[id] = {style:{},setAttribute(k,v){this[k]=v},replaceChildren(...options){this.options=options}};
}
nodes.dataset.textContent = html.split('id="dataset">')[1].split('</script>')[0];
nodes.order.value='Aliased';
const data=JSON.parse(nodes.dataset.textContent);
const context={
  document:{getElementById:id=>nodes[id]},
  Option:function(label,value){this.label=label;this.value=value}
};
vm.runInNewContext(html.split('<script>')[1].split('</script>')[0],context);
assert.equal(nodes.state.textContent,'Target rejected');
assert.equal(nodes.wasted.textContent,'415,318');
nodes.p3.onclick();
assert.equal(nodes.state.textContent,'Waiting for confirmation');
assert.equal(nodes.work.textContent,'0');
const statuses=new Set();
let count=0;
for(const order of new Set(data.map(x=>x.order))){
  assert(html.includes('>'+order+'</option>'));
  nodes.order.value=order;
  nodes.order.onchange();
  assert(nodes.desc.textContent);
  data.filter(x=>x.order===order).forEach((row,i)=>{
    nodes['p'+i].onclick();
    assert.equal(nodes['p'+i]['aria-pressed'],'true');
    assert.equal(nodes['s'+i].textContent,row.saved.toLocaleString('en-US'));
    assert.equal(parseFloat(nodes['b'+i].style.width),100*row.saved/4389);
    assert.equal(nodes.sample.options.length,row.samples.length);
    row.samples.forEach((x,j)=>{
      nodes.sample.value=nodes.sample.options[j].value;
      nodes.sample.onchange();
      assert(nodes.why.textContent.includes('observed '+x.arm+'.'));
      assert(nodes.why.textContent.includes('edge '+x.end+' versus '+x.fixed+' on'));
      assert(nodes.table.textContent.includes('tag '+x.tag+' ·'));
      statuses.add(nodes.state.textContent);
      count++;
    });
  });
}
assert.equal(statuses.size,5);
console.log(count+' sample views across '+data.length+' configurations passed in a mock DOM');
