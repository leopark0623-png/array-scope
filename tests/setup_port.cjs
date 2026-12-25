'use strict';
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const read = path => fs.readFileSync(path,'utf8');
const page = read('duplex.html');
const ui = Object.fromEntries(Array.from(page.matchAll(/ id="(\w+)"/g), m=>[m[1],{}]));
const context = {document:{getElementById:id=>ui[id]}};
ui.scenario.value = '0';
for (const path of ['examples/setup-data.js','examples/setup-view.js']) {
  assert.ok(page.includes('src="'+path+'"'));
  vm.runInNewContext(read(path),context);
}
const svg = ui.portPlot.innerHTML+'\n';
assert.match(ui.portDetail.textContent,/Round robin — send A on tag 1/);
if (process.argv.includes('--write')) fs.writeFileSync('examples/setup.svg',svg);
else assert.equal(read('examples/setup.svg'),svg);
let checked = 0;
for (const [i,spans] of [[21,17,18],[14,18,20],[12,12,11]].entries()) {
  ui.scenario.value = String(i);
  ui.scenario.onchange();
  const last = Math.max(...spans)+[3,2,4][i];
  assert.equal(+ui.portClock.max,last);
  for (let t=0;t<=last;t++) {
    ui.portClock.value = String(t);
    ui.portClock.oninput();
    const plot = ui.portPlot.innerHTML, detail = ui.portDetail.textContent;
    assert.doesNotMatch(plot+detail,/undefined|NaN/);
    assert.equal(ui.portLabel.textContent,'Clock '+t+' of '+last);
    assert.deepEqual(Array.from(plot.matchAll(/font-size="24"[^>]*>(\d+)</g),m=>+m[1]),spans);
    if (i===0 && t===8) assert.match(detail,/discard stale a on tag 0/);
    if (i===1 && t===5) assert.match(detail,/send B.*Request first — missed/);
    if (i===2 && t===3) assert.match(detail,/waits/);
    if (t===last) assert.match(detail,/publish −16,256/);
    checked++;
  }
}
console.log('Shared setup viewer passed',checked,'clock selections');
