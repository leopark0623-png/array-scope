'use strict';
const assert=require('node:assert/strict');
const fs=require('node:fs'), vm=require('node:vm');
const read=path=>fs.readFileSync(path,'utf8');
const html=read('duplex.html');
const ui=Object.fromEntries(Array.from(html.matchAll(/ id="(\w+)"/g),m=>[m[1],{}]));
const ctx=vm.createContext({document:{getElementById:id=>ui[id]}});
for(const path of ['examples/job-latency.js','examples/latency-view.js']){
  assert.ok(html.includes('src="'+path+'"'));
  vm.runInContext(read(path),ctx);
}
const runs=vm.runInContext('latencyRuns',ctx);
const svg=ui.latPlot.innerHTML+'\n';
assert.match(svg,/Issue order \+63, Baseline replay 0, Slow job 0 write 0, Slow jobs 0 \+ 1 writes \+1/);
assert.match(svg,/76 → 140/);
if(process.argv.includes('--write')) fs.writeFileSync('examples/latency.svg',svg);
else assert.equal(read('examples/latency.svg'),svg);
for(const mask of ['1','0001']){
  ui.latMask.value=mask;
  ui.latMask.onchange();
  for(let d=1;d<=64;d++){
    ui.latD.value=String(d);
    ui.latD.oninput();
    const plot=ui.latPlot.innerHTML;
    assert.doesNotMatch(plot,/NaN|Infinity|undefined/);
    assert.ok(ui.latCmd.textContent.endsWith('--delay '+d+' --mask '+mask));
    const rows=runs[mask][d-1];
    assert.deepEqual(rows[0][0],rows[1][0]);
    assert.equal(rows[2][0][0],rows[2][1][0]);
    const reads=Array.from(plot.matchAll(/>(\d+) → (\d+)<\/text>/g),m=>m[1]+','+m[2]);
    for(const pair of rows){
      for(const [t,a,b,w] of pair){
        assert.equal(reads.shift(),a+','+b);
        assert.ok(a<b && b<t && (w===null || w<t));
        assert.equal(mask[b%mask.length],'1');
        if(w!==null) assert.equal(mask[w%mask.length],'1');
      }
    }
    assert.equal(reads.length,0);
  }
}
ui.latShort.onclick();
assert.equal(ui.latD.value,'2');
ui.latHome.onclick();
assert.equal(ui.latPlot.innerHTML+'\n',svg);
console.log('128 settings, four comparisons each, and two presets checked');
