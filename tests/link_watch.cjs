const fs=require('node:fs'),vm=require('node:vm'),assert=require('node:assert/strict');
const html=fs.readFileSync(process.argv[2]||'link-watch.html','utf8');
assert.doesNotMatch(html,/<script src=/);
const nodes={};
for(const [,id] of html.matchAll(/ id="(\w+)"/g)){
  assert.ok(!nodes[id]);
  nodes[id]={children:[],replaceChildren(){this.children=[]},appendChild(n){this.children.push(n)}};
}
const script=html.match(/<script>([\s\S]*?)<\/script>/)[1];
vm.runInNewContext(script,{document:{getElementById:id=>nodes[id],
  createElement:()=>({setAttribute(k,v){this[k]=v},focus(){this.focused=true}})}});
const ui=nodes;
assert.equal(ui.result.textContent,'Tagged saves 8 clocks');
assert.match(ui.tagged.textContent,/hold old #2/);
assert.match(ui.fault.textContent,/hold live #6/);
ui.next.onclick();
assert.match(ui.drain.textContent,/discard old #2 · issue #8 due 13/);
ui.prev.onclick();
assert.equal(Number(ui.clock.value),7);
ui.slow.onclick();
assert.ok(ui.fault.hidden);
assert.equal(ui.result.textContent,'Drain saves 2 clocks');
ui.late.onclick();
assert.match(ui.reason.textContent,/old #2 ties live #10/);
ui.fast.onclick();
let wins=0,losses=0,hidden=0,faults=0,positions=0,second=0;
for(const mask of ui.mask.children){
  ui.mask.value=mask.value;ui.mask.onchange();
  for(const middle of ui.middle.children){
    ui.middle.value=middle.value;ui.middle.onchange();
    for(let x=1;x<=7;x++)for(let z=5;z<=11;z++){
      const idx=8*x+z-4;
      ui.map.children[idx].onclick();
      const cell=ui.map.children[idx];
      assert.ok(cell.focused);
      assert.equal(cell['aria-pressed'],'true');
      assert.equal(ui.map.children.filter(c=>c['aria-pressed']==='true').length,1);
      assert.equal(ui.config.textContent,'Latency ['+[x,middle.value,z].join(', ')+'] · mask '+mask.value);
      const length=node=>Number(node.textContent.match(/(\d+) clocks/)[1]);
      const delta=length(ui.drain)-length(ui.tagged);
      assert.equal(Number(cell.textContent),delta);
      wins+=Number(delta>0);losses+=Number(delta<0);
      if(!ui.fault.hidden){
        faults++;
        hidden+=Number(length(ui.fault)===length(ui.tagged));
        assert.match(ui.tagged.textContent,/old #2/);
        const live=Number(ui.fault.textContent.match(/live #(\d+)/)[1]);
        assert.equal(live+[x,Number(middle.value),z][live%3],2+z);
        assert.ok(ui.reason.textContent.includes('ties live #'+live+'.'));
        second+=Number(live!==6);
      }
      for(let t=0;t<=Number(ui.clock.max);t++){
        ui.clock.value=String(t);ui.clock.oninput();
        const ready=mask.value[t%mask.value.length]==='1';
        for(const r of [ui.tagged,ui.drain,ui.fault]){
          if(r.hidden)continue;
          assert.doesNotMatch(r.textContent,/NaN|undefined/);
          assert.equal(r.textContent.includes('finished'),t>=length(r));
          assert.equal(r.textContent.includes('reset'),t===3);
          assert.doesNotMatch(r.textContent,ready?/hold /:/discard |accept /);
        }
        positions++;
      }
      assert.ok(ui.next.disabled);
      ui.jump.onclick();
      assert.equal(Number(ui.clock.value),z+2);
    }
  }
}
assert.deepEqual([wins,losses,faults,second,hidden,positions],[967,61,213,45,21,31353]);
console.log('Mock DOM checked 1176 cells and',positions,'clock selections');
