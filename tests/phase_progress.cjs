// Run the shipped controller headlessly. Python separately checks its data.
const assert = require('node:assert/strict'), vm = require('node:vm');
const page = require('node:fs').readFileSync('phase-progress.html','utf8');
const ui = Object.fromEntries([...page.matchAll(/\bid="(\w+)"/g)].map(m=>[m[1],{
  setAttribute(k,v){this[k]=v}
}]));
ui.data.textContent = page.split('<script id="data" type="application/json">')[1].split('</script>')[0];
ui.packet.value='20'; ui.lag.value='0'; ui.panel.value='directed';
vm.runInNewContext(page.split('<script>')[1].split('</script>')[0],{document:{getElementById:id=>ui[id]}});
const data=JSON.parse(ui.data.textContent);
assert.match(ui.outcome.textContent,/32 clocks earlier/);
for(const state of ['fixed','moving']){
  ui[state].onclick();
  assert.equal(ui[state]['aria-pressed'],'true');
  if(state==='fixed')assert.match(ui.outcome.textContent,/26 clocks later/);
  for(let i=1;i<=32;i++){
    ui.packet.value=String(i); ui.packet.oninput();
    const values=Array.from(ui.events.innerHTML.matchAll(/<td>(\d+)<\/td>/g),m=>+m[1]);
    assert.deepEqual(values,data.witness[state].flatMap(({commit,pairs})=>{
      const [g,u]=pairs[i-1];
      return [g,u,u-g,commit];
    }));
    assert.equal(ui.plot.innerHTML.match(/<rect /g).length,64);
    assert.doesNotMatch(ui.plot.innerHTML,/NaN|undefined/);
  }
  ui.jump.onclick(); assert.equal(ui.packet.value,'20');
}
for(const [panel,delta] of Object.entries({pilot:[4,-22],directed:[148,84],phase:[38,0]})){
  ui.panel.value=panel; ui.panel.onchange();
  for(const lag of [0,1]){
    ui.lag.value=String(lag); ui.lag.onchange();
    if(delta[lag]===0) assert.match(ui.total.textContent,/same total clocks/);
    else assert.ok(ui.total.textContent.includes(Math.abs(delta[lag])+' '+(delta[lag]>0?'fewer':'more')));
  }
}
console.log('64 request selections and six workload groups checked');
