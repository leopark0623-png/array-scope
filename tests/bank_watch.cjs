const fs=require('node:fs'),vm=require('node:vm'),assert=require('node:assert/strict');
const html=fs.readFileSync(process.argv[2]||'bank-watch.html','utf8');
assert.doesNotMatch(html,/<script src=/);
const nodes={};
for(const [,id] of html.matchAll(/ id="(\w+)"/g)){
  assert.ok(!nodes[id]);
  nodes[id]={children:[],replaceChildren(){this.children=[]},appendChild(n){this.children.push(n)}};
}
nodes.mask.value=html.match(/<option selected>(\d+)/)[1];
const script=html.match(/<script>([\s\S]*?)<\/script>/)[1];
vm.runInNewContext(script,{document:{getElementById:id=>nodes[id],createElement:()=>({})}});
assert.equal(nodes.stats.textContent,'Clean 8 clocks · Fault 8 clocks · All mesh samples match');
assert.equal(Number(nodes.clock.value),3);
assert.match(nodes.clean.textContent,/A0→1, B0→1/);
assert.match(nodes.changed.textContent,/Issue: none/);
nodes.next.onclick();
assert.match(nodes.clean.textContent,/held from clock 3/);
assert.match(nodes.changed.textContent,/A0→1, B0→1/);
nodes.prev.onclick();
assert.equal(Number(nodes.clock.value),3);
nodes.mask.value='1';nodes.mask.onchange();
assert.equal(nodes.stats.textContent,'Clean 7 clocks · Fault 8 clocks · Mesh samples differ');
let trials=0,positions=0,hidden=0;
assert.equal(nodes.job.children.length,5);
for(const job of nodes.job.children){
  nodes.job.value=job.value;nodes.job.onchange();
  for(const mask of ['1','01','001','101']){
    nodes.mask.value=mask;nodes.mask.onchange();
    for(const f of nodes.fault.children){
      nodes.fault.value=f.value;nodes.fault.onchange();
      trials++;
      hidden+=Number(nodes.stats.textContent.includes('All mesh samples match'));
      const miss=Number(f.textContent.split(' ')[1]);
      assert.equal(Number(nodes.clock.value),miss);
      assert.equal(nodes.grid.children.find(c=>c.className?.includes('miss')).textContent,'R+×');
      for(let t=0;t<=Number(nodes.clock.max);t++){
        nodes.clock.value=String(t);nodes.clock.oninput();
        assert.equal(nodes.at.textContent,'Clock '+t+' · response ready '+mask[t%mask.length]);
        assert.equal(nodes.grid.children.length,24);
        const cells=nodes.grid.children.filter(c=>c.className?.includes('focus'));
        assert.equal(cells.length,3);
        assert.equal(cells[0].textContent,String(t));
        if(t<miss)assert.equal(cells[1].textContent,cells[2].textContent);
        for(const [i,node] of [[1,nodes.clean],[2,nodes.changed]]){
          const symbol=cells[i].textContent;
          assert.equal(symbol.includes('H'),node.textContent.includes('held from'));
          assert.equal(symbol.includes('R'),node.textContent.includes('accepted from'));
          assert.equal(symbol.includes('I'),node.textContent.includes('→'));
          assert.equal(symbol==='–',node.textContent.includes('finished'));
          assert.doesNotMatch(node.textContent,/undefined|NaN/);
        }
        positions++;
      }
      assert.ok(nodes.next.disabled);
      nodes.jump.onclick();
      assert.equal(Number(nodes.clock.value),miss);
    }
  }
}
assert.deepEqual([trials,hidden],[220,137]);
console.log('Mock DOM checked',positions,'clock selections across',trials,'refill faults');
