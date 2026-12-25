'use strict';
const assert = require('node:assert/strict');
const fs = require('node:fs'), vm = require('node:vm');
const read = path=>fs.readFileSync(path,'utf8');
const html = read('duplex.html');
const ui = Object.fromEntries(Array.from(html.matchAll(/ id="(\w+)"/g),m=>[m[1],{}]));
const context = vm.createContext({document:{getElementById:id=>ui[id]}});
for(const path of ['examples/bank-data.js','examples/bank-view.js']){
  assert.ok(html.includes('src="'+path+'"'));
  vm.runInContext(read(path),context);
}
const data=vm.runInContext('bankRuns',context);
const svg=ui.bankPlot.innerHTML+'\n';
assert.match(svg,/Two banks take 8 clocks less/);
if(process.argv.includes('--write')) fs.writeFileSync('examples/banks.svg',svg);
else assert.equal(svg,read('examples/banks.svg'));
for(let i=0;i<3;i++){
  ui.bankCase.value=String(i);
  ui.bankCase.onchange();
  for(let d=1;d<=64;d++){
    ui.bankDelay.value=String(d);
    ui.bankDelay.oninput();
    const plot=ui.bankPlot.innerHTML;
    assert.doesNotMatch(plot,/NaN|undefined|Infinity/);
    const x=[8,9,17][i];
    assert.equal(ui.bankCmd.textContent,'python3 -B examples/spill_banks.py --delay '+d+(i?' --second '+x:''));
    const rows=Array.from(plot.matchAll(/>(\d+) → (\d+)<\/text>/g),m=>[+m[1],+m[2]]);
    data[i][d-1].forEach((j,k)=>{
      assert.equal(j.commit-x,j.recovery);
      assert.ok(plot.includes('Publish at '+j.commit));
      assert.ok(j.transfers.length<=4);
      j.transfers.forEach(([a,b,g,op,pos,val],n)=>{
        assert.deepEqual(rows.shift(),[a,b]);
        assert.equal(pos,k*256*(g%2));
        assert.ok(b>=a+(n%3?1:d) && b<j.commit);
        assert.equal(val,g===0?10:i && g===1?77:-16256);
      });
    });
    assert.equal(rows.length,0);
  }
}
ui.bankLoss.onclick();
assert.match(ui.bankStatus.textContent,/63 clocks more/);
ui.bankWrap.onclick();
assert.match(ui.bankStatus.textContent,/Same recovery time/);
ui.bankWin.onclick();
assert.equal(ui.bankPlot.innerHTML+'\n',svg);
console.log('192 paired spill traces and three presets checked');
