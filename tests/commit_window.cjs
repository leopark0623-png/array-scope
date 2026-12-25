'use strict';
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const read = path => fs.readFileSync(path,'utf8');
const html = read('duplex.html');
const ui = Object.fromEntries(Array.from(html.matchAll(/ id="(\w+)"/g),m=>[m[1],{}]));
const context = vm.createContext({document:{getElementById:id=>ui[id]}});
for(const path of ['examples/commit-data.js','examples/commit-view.js']){
  assert.ok(html.includes('src="'+path+'"'));
  vm.runInContext(read(path),context);
}
const data = vm.runInContext('commitWindow',context);
const svg = ui.commitPlot.innerHTML+'\n';
assert.match(svg,/Different jobs/);
assert.match(svg,/−16,256/);
assert.match(svg,/16,129/);
if(process.argv.includes('--write')) fs.writeFileSync('examples/commit.svg',svg);
else assert.equal(read('examples/commit.svg'),svg);
for(const mask of ['1','00001']){
  const [first,last] = mask==='1'?[15,18]:[19,19];
  ui.sinkMask.value=mask;
  ui.sinkMask.onchange();
  assert.ok(ui.commitSummary.textContent.includes(mask==='1'?'35 exceed':'50 exceed'));
  for(const [button,time] of [['onFire',first],['pastFire',first+1],['pastBoth',last+1]]){
    ui[button].onclick();
    assert.equal(+ui.secondReset.value,time);
  }
  assert.equal(data.traces[mask].length,20);
  for(let t=2;t<=21;t++){
    ui.secondReset.value=String(t);
    ui.secondReset.oninput();
    const plot=ui.commitPlot.innerHTML;
    assert.doesNotMatch(plot,/undefined|NaN|Infinity/);
    assert.ok(plot.includes('Reset at 1 and '+t+'   •   Ready mask '+mask));
    assert.equal(ui.commitStatus.textContent.includes('Different jobs'),t>first && t<=last);
    assert.ok(ui.commitCmd.textContent.endsWith('--reset '+t));
    const paths=data.traces[mask][t-2];
    const events=Array.from(plot.matchAll(/>([GXIABTMCwV])<\/text>/g),m=>m[1]).join('');
    assert.equal(events,paths.map(j=>j.line).join(''));
    paths.forEach((j,i)=>{
      const g=t<=[first,last][i]?2:1;
      assert.equal(j.commit[0],g);
      assert.equal(j.line.length,j.commit[1]+1);
      assert.ok(j.line.endsWith('V') && j.line.length<=35);
      assert.equal(j.line[t],g===2?'X':undefined);
      assert.equal(j.value,g===2?16129:-16256);
      assert.equal(j.discarded,g===2 && t>=(i?18:15)?4:0);
      for(let k=0;k<j.line.length;k++) if('wV'.includes(j.line[k]))
        assert.equal(j.line[k],mask[k%mask.length]==='1'?'V':'w');
    });
  }
}
console.log('40 paired timelines and six navigation shortcuts checked');
