'use strict';
const fs = require('node:fs'), vm = require('node:vm'), assert = require('node:assert/strict');
const read = path => fs.readFileSync(path, 'utf8');
const html = read('duplex.html');
const ui = Object.fromEntries(Array.from(html.matchAll(/ id="(pair\w+)"/g), m => [m[1],{}]));
const ctx = vm.createContext({document:{getElementById:id => ui[id]}});
for (const [name, value] of Object.entries({D:'64', Mask:'0001', Reset:'38', Pos:'2'})) {
  ui['pair'+name].value = value;
}
for (const path of ['examples/pair-replay.js','examples/pair-view.js']) {
  assert.ok(html.includes('src="'+path+'"'));
  vm.runInContext(read(path),ctx);
}
const svg = ui.pairPlot.innerHTML + '\n';
assert.match(svg,/saves 8 clocks/);
const path = 'examples/pair-replay.svg';
if (process.argv.includes('--write')) fs.writeFileSync(path,svg);
else assert.equal(svg,read(path));
const data = vm.runInContext('pairSamples',ctx);
let checked = 0;
for (const mask of ['0001','1']) for (const x of [23,38,31]) for (const pos of [0,2]) {
  ui.pairMask.value = mask;
  ui.pairReset.value = String(x);
  ui.pairPos.value = String(pos);
  for (let d=1; d<=64; d++) {
    ui.pairD.value = String(d);
    ui.pairD.oninput();
    const rows = data[[mask,x,pos,d].join('-')];
    const plot = ui.pairPlot.innerHTML;
    assert.doesNotMatch(plot,/NaN|undefined|Infinity/);
    assert.ok(ui.pairCmd.textContent.endsWith(`--mask ${mask} --second ${x} --middle ${pos} --delay ${d} --keep${x===31 ? " --read" : ""}`));
    const numbers = Array.from(plot.matchAll(/>(\d+)<\/text>/g),m => Number(m[1]));
    assert.deepEqual(numbers,Array.from(rows.flat(2)));
    const diff = rows[1][1][0] - rows[2][1][0];
    if (x === 31) {
      if (mask === '0001' && pos === 2 && d === 64) {
        assert.equal(diff, -18);
        assert.match(plot,/costs 18 clocks/);
        const reverse = 'examples/pair-read.svg';
        if (process.argv.includes('--write')) fs.writeFileSync(reverse,plot+'\n');
        else assert.equal(read(reverse),plot+'\n');
      }
    } else assert.ok(diff >= 5 && diff <= 20 && plot.includes('saves '+diff+' clocks'));
    checked++;
  }
}
assert.equal(checked,768);
console.log(checked,'settings checked');
