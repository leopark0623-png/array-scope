const assert=require('node:assert/strict');
const html=require('node:fs').readFileSync('port-replay.html','utf8');
const nodes={};
function create(){
  return {setAttribute(k,v){this[k]=v;},appendChild(child){nodes[child.id]=child;}};
}
for(const [,id] of html.matchAll(/ id="(\w+)"/g)){
  assert(!nodes[id]);
  nodes[id]=create();
}
nodes.runs.textContent=html.split('id="runs">')[1].split('</script>')[0];
const {cases,plans}=JSON.parse(nodes.runs.textContent);
assert.equal(Object.keys(cases).length,127);
require('node:vm').runInNewContext(html.split('<script>')[1].split('</script>')[0],{
  document:{getElementById:id=>nodes[id],createElement:create}
});
assert.match(nodes.summary.textContent,/101 ties · 26 faster with reuse · 9 save seven/);
function missed(){
  assert.match(nodes.stamp.textContent,/Clock 12 · READY 1/);
  assert.match(nodes.aInfo.innerHTML,/Collecting words.*W1 \/ W2 · 0 buffered/);
  assert.match(nodes.bInfo.innerHTML,/Transfer accepted.*W2 \/ W3 · 1 buffered/);
  assert.equal(nodes.aStats.textContent,'42 cycles · 13 word reads');
  assert.equal(nodes.bStats.textContent,'35 cycles · 9 word reads');
}
missed();
nodes.next.onclick();
assert.match(nodes.aInfo.innerHTML,/Transfer accepted.*W3 \/ — · 2 buffered/);
assert.match(nodes.bInfo.innerHTML,/Transfer accepted.*— \/ — · 1 buffered/);
nodes.prev.onclick();
missed();
nodes.hidden.onclick();
assert(nodes.bit6.disabled);
nodes.bit6.onclick();
assert.match(nodes.delta.textContent,/0000001 · Same finish/);
let clocks=0;
for(const [mask,pair] of Object.entries(cases)){
  nodes.open.onclick();
  for(let i=0;i<7;i++)if(mask[i]==='0')nodes['bit'+i].onclick();
  nodes.jump.onclick();
  assert.equal(+nodes.clock.value,pair[0][1][1]);
  assert(nodes.delta.textContent.startsWith(mask+' · '));
  for(let i=0;i<7;i++)assert.equal(nodes['bit'+i]['aria-pressed'],String(mask[i]==='1'));
  for(let t=0;t<pair[0][0];t++){
    nodes.clock.value=String(t);
    nodes.clock.oninput();
    assert.equal(nodes.stamp.textContent,'Clock '+t+' · READY '+mask[t%7]);
    for(const [k,key] of ['a','b'].entries()){
      const [len,ticks,transfers]=pair[k];
      const plan=k?plans.reuse:plans.reread;
      const tick=ticks.indexOf(t);
      const ix=transfers.findIndex(([a,b])=>a<=t&&t<=b);
      const info=nodes[key+'Info'].innerHTML;
      const rail=nodes[key+'Rail'].innerHTML;
      assert.equal((rail.match(/ active/g)||[]).length,1);
      if(t>=len)assert.match(info,/Finished/);
      else if(t===len-1)assert.match(info,/Matrix committed/);
      else if(ix>=0){
        const [start,fire]=transfers[ix];
        assert(info.includes(t===fire?'Transfer accepted':'Waiting for ready'));
        assert.equal(mask[t%7],t===fire?'1':'0');
        if(t>start)assert(info.includes('Both ports idle'));
      }else assert(info.includes(tick<0?'No output transfer':'Collecting words'));
      if(tick>=0){
        const [tile,offset,before]=plan[tick];
        assert(info.includes('Tile '+tile+' · byte '+offset));
        assert(info.includes(before+' buffered'));
      }
    }
    clocks++;
  }
  nodes.next.onclick();
  assert.equal(+nodes.clock.value,pair[0][0]-1);
}
nodes.miss.onclick();
missed();
console.log('Verified controls and both timelines at',clocks,'clock positions');
