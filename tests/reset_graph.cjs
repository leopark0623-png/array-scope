'use strict';
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const read = path=>fs.readFileSync(path,'utf8');
const html = read('duplex.html');
const ui = Object.fromEntries(Array.from(html.matchAll(/ id="(\w+)"/g),m=>[m[1],{}]));
const context=vm.createContext({document:{getElementById:id=>ui[id]}});
for(const path of ['examples/reset-graph.js','examples/burst-view.js']){
  assert.ok(html.includes('src="'+path+'"'));
  vm.runInContext(read(path),context);
}
const rows=vm.runInContext('resetGraph',context);
const svg=ui.burstPlot.innerHTML+'\n';
assert.equal(rows.length,131);
assert.equal(rows.reduce((s,r)=>s+r.states,0),71203);
assert.match(ui.burstReadout.textContent,/Eager — busy before edge: 0 \(A\). send A on tag 1/);
assert.match(ui.burstReadout.textContent,/Timeout 4 — busy before edge: 0 \(A\), 1 \(A\). idle/);
if(process.argv.includes('--write')) fs.writeFileSync('examples/bursts.svg',svg);
else assert.equal(read('examples/bursts.svg'),svg);
let clocks=0;
for(const filter of ['fail','keep']){
  ui.burstFilter.value=filter;
  ui.burstFilter.onchange();
  const ids=Array.from(ui.burstChoice.innerHTML.matchAll(/value="(\d+)"/g),m=>+m[1]);
  assert.equal(ids.length,filter==='fail'?41:90);
  for(const id of ids){
    const r=rows[id];
    ui.burstChoice.value=String(id);
    ui.burstChoice.onchange();
    assert.equal(r.spans[1]-r.spans[0]>3,filter==='fail');
    assert.equal(ui.burstCmd.textContent.split(' ').slice(-3).join(' '),r.delays.join(' ')+' '+r.mask);
    const busy=[new Map(),new Map()];
    for(let t=0;t<=ui.burstTime.max;t++){
      ui.burstTime.value=t;
      ui.burstTime.oninput();
      const plot=ui.burstPlot.innerHTML;
      assert.doesNotMatch(plot,/NaN|undefined|Infinity/);
      assert.ok(plot.includes('Clock '+t+' selected'));
      r.paths.forEach((path,i)=>{
        const msg=ui.burstReadout.textContent.split('   •   ')[i];
        if(t>r.resets.at(-1)+r.spans[i]) return assert.match(msg,/finished/);
        for(const tag of [0,1]) assert.equal(msg.includes(tag+' ('),busy[i].has(tag));
        if(r.resets.includes(t)) assert.match(msg,/reset/);
        for(const [clock,code,tag] of path) if(clock===t){
          assert.ok(!r.resets.includes(t));
          assert.equal(r.mask[t%5],'1');
          assert.ok(msg.endsWith('tag '+tag));
          if('AB'.includes(code)){
            assert.ok(!busy[i].has(tag));
            busy[i].set(tag,[t,code]);
          }else{
            const [start,word]=busy[i].get(tag);
            assert.equal(code,r.resets.some(x=>x>start && x<t)?'s':word.toLowerCase());
            busy[i].delete(tag);
          }
        }
      });
      clocks++;
    }
    assert.equal(busy[0].size+busy[1].size,0);
  }
}
ui.burstHome.onclick();
assert.equal(ui.burstPlot.innerHTML+'\n',svg);
console.log(rows.length,'paired C++ traces and',clocks,'cursor positions checked');
