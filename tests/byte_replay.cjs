const assert = require('node:assert/strict');
const html = require('node:fs').readFileSync('byte-replay.html','utf8');
const nodes = {};
for(const [,id] of html.matchAll(/ id="(\w+)"/g)){
  assert(!nodes[id]);
  nodes[id]={setAttribute(key,val){this[key]=val;}};
}
nodes.runs.textContent = html.split('id="runs">')[1].split('</script>')[0];
nodes.choice.selectedIndex=0;
const {report,cases}=JSON.parse(nodes.runs.textContent);
for(const bus of ['parallel','priority']){
  assert.deepEqual(report[bus+'/-128'],[78,0,51,0]);
  assert.deepEqual(report[bus+'/1'],[72,6,51,72]);
  assert.deepEqual(report[bus+'/0'],[0,78,51,0]);
}
require('node:vm').runInNewContext(html.split('<script>')[1].split('</script>')[0],{
  document:{getElementById:id=>nodes[id]}
});
assert.equal(+nodes.clock.value,100);
assert.match(nodes.note.textContent,/Expected 84, stored 04/);
let checked=0;
for(const [i,c] of cases.entries()){
  nodes.choice.selectedIndex=i;
  nodes.choice.onchange();
  assert.equal(nodes.jump.disabled,!c.errors.length);
  assert.equal(nodes.reset.disabled,i===2);
  assert.equal(nodes.source.disabled,i===2);
  assert.equal(nodes.back.disabled,i===2);
  if(!nodes.source.disabled){
    nodes.back.onclick();
    assert.equal(+nodes.clock.value,49);
    assert.match(nodes.word.textContent,/C\[0,0\]/);
    nodes.source.onclick();
    assert.equal(+nodes.clock.value,[100,178,null,100,106][i]);
    assert.match(nodes.origin.textContent,/G0 clock 49/);
    assert.equal(nodes.audit['data-flag'],'yes');
    if(i===3 || i===4){
      assert(!nodes.grid.innerHTML.includes('class="bad"'));
      assert.match(nodes.origin.textContent,i===3?/all values match/:/6 clocks later/);
    }
    nodes.prev.onclick();
    assert.equal(nodes.audit['data-flag'],'no');
  }
  if(!nodes.reset.disabled){
    nodes.reset.onclick();
    assert.equal(+nodes.clock.value,c.cut);
    assert.equal((nodes.grid.innerHTML.match(/—/g)||[]).length,8);
  }
  if(!nodes.jump.disabled){
    nodes.jump.onclick();
    assert.equal(+nodes.clock.value,c.errors[0][0]);
    nodes.prev.onclick();
    assert(!nodes.grid.innerHTML.includes('class="bad"'));
    nodes.next.onclick();
    assert(nodes.grid.innerHTML.includes('class="bad"'));
  }
  for(const [t,r] of c.rows.entries()){
    nodes.clock.value=String(t);
    nodes.clock.oninput();
    assert(nodes.stage.textContent.startsWith('Clock '+t+' / '));
    assert(nodes.bus.textContent.includes('· '+r[5]+' bytes pending'));
    const stale=c.reused.filter(([when])=>when<=t).length;
    assert.equal(nodes.audit['data-flag'],stale?'yes':'no');
    if(stale) assert(nodes.status.textContent.endsWith('· '+stale));
    const changed=c.errors.filter(([when,a])=>when<=t && Math.floor(a/4)===c.col);
    assert.equal((nodes.grid.innerHTML.match(/class="bad"/g)||[]).length,changed.length);
    checked++;
  }
  nodes.end.onclick();
  assert(nodes.next.disabled);
  assert(nodes.bus.textContent.endsWith('published generation '+(i===2?0:1)));
  assert(nodes.result.textContent.endsWith('correct '+c.good+' · faulty '+c.bad));
}
console.log(checked,'clock positions checked across five traces');
