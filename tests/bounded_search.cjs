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
nodes.group.value='Shifted';
const context={document:{getElementById:id=>nodes[id]},
               Option:function(label,value){this.label=label;this.value=value}};
vm.runInNewContext(html.split('<script>')[1].split('</script>')[0],context);
assert.match(nodes.verdict.textContent,/8 clocks later/);
assert.match(nodes.log.textContent,/cutoff/);
nodes.policy.value='8';
nodes.policy.onchange();
assert.match(nodes.verdict.textContent,/Same finish/);
assert.match(nodes.log.textContent,/accepted/);
const data=JSON.parse(nodes.dataset.textContent);
let views=0;
for(const [name,set] of Object.entries(data)){
  assert(html.includes('>'+name+'</option>'));
  nodes.group.value=name;
  nodes.group.onchange();
  assert.equal(nodes.pair.options.length,set.examples.length);
  assert.equal(nodes.policy.options.length,set.summaries.length);
  set.summaries.forEach((r,i)=>{
    nodes.policy.value=nodes.policy.options[i].value;
    nodes.policy.onchange();
    for(const k of ['work','saved','cut']) assert.equal(nodes[k].textContent,r[k].toLocaleString('en-US'));
    for(const k of ['workbar','gainbar']) assert(parseFloat(nodes[k].style.width)<=100);
    set.examples.forEach((q,j)=>{
      nodes.pair.value=nodes.pair.options[j].value;
      nodes.pair.onchange();
      const plan=q.plans[i];
      assert(nodes.rows.innerHTML.endsWith('<td>'+plan.pub+'</td><td>'+plan.end+'</td></tr>'));
      assert(nodes.descriptor.textContent.includes('Read '+q.key[3]+' ·'));
      for(const [edge,probes,events] of plan.trials){
        assert(nodes.log.textContent.includes('Edge '+edge+' · '+probes+' probes + '+events+' events'));
      }
      const d=plan.end-q.plans[0].end;
      assert(nodes.verdict.textContent.includes(d===0?'Same finish':Math.abs(d)+' clocks '+(d>0?'later':'earlier')));
      views++;
    });
  });
}
console.log(views+' policy and trace combinations passed in a mock DOM');
