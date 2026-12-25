'use strict';
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const read = path=>fs.readFileSync(path,'utf8');
const page = read('duplex.html');
const ui = Object.fromEntries(Array.from(page.matchAll(/ id="(\w+)"/g),m=>[m[1],{}]));
const context = {document:{getElementById:id=>ui[id]}};
vm.createContext(context);
for(const path of ['examples/guard-data.js','examples/guard-view.js']){
  assert.ok(page.includes('src="'+path+'"'));
  vm.runInContext(read(path),context);
}
const rows = vm.runInContext('guardRows',context);
const svg = ui.guardPlot.innerHTML+'\n';
assert.equal(new Set(rows.map(r=>r.slice(0,3).join(','))).size,480);
assert.equal(rows.length,480);
assert.match(svg,/49 of 480/);
assert.match(ui.guardStatus.textContent,/183 limit violations.*12420/);
if(process.argv.includes('--write')) fs.writeFileSync('examples/guard.svg',svg);
else assert.equal(read('examples/guard.svg'),svg);

const opts = el=>Array.from(el.innerHTML.matchAll(/value="(.*?)"/g),m=>m[1]);
let count = 0;
for(const a of opts(ui.delayA)) for(const b of opts(ui.delayB)) for(const m of opts(ui.guardMask)){
  ui.delayA.value=a;
  ui.delayB.value=b;
  ui.guardMask.value=m;
  ui.guardMask.onchange();
  const plot = ui.guardPlot.innerHTML;
  assert.doesNotMatch(plot,/NaN|undefined|Infinity/);
  const subset = rows.filter(r=>(!a||r[0]===+a)&&(!b||r[1]===+b)&&(!m||r[2]===m));
  assert.ok(plot.includes(subset.length*20+' reset scenarios'));
  const stale = subset.reduce((s,r)=>s+(r[8][6]>3?r[7]:r[8])[1],0);
  assert.ok(plot.includes('>'+stale+'</text>'));
  for(const [field,col,extreme] of [['slowCase',6,Math.max],['fastCase',5,Math.min]]){
    const [da,db,mask,x,y] = ui[field].textContent.split(' ').slice(-5);
    const row = subset.find(r=>r[0]===+da && r[1]===+db && r[2]===mask);
    assert.equal(row[8][col],extreme(...subset.map(r=>r[8][col])));
    assert.equal(row[col],(+x-1)*5+(+y-+x-1));
  }
  count++;
}
assert.equal(count,775);
ui.showLoss.onclick();
assert.match(ui.guardStatus.textContent,/Rejected/);
assert.match(ui.slowCase.textContent,/8 4 00111 4 8$/);
ui.clearGuard.onclick();
assert.equal(ui.guardPlot.innerHTML+'\n',svg);
console.log(count,'issue guard filters checked');
