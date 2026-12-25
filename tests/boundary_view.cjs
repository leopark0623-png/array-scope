'use strict';
const fs = require('node:fs'), vm = require('node:vm'), assert = require('node:assert/strict');
const html = fs.readFileSync('duplex.html','utf8');
const ui = Object.fromEntries([...html.matchAll(/ id="(edge\w+)"/g)].map(m=>[m[1],{}]));
const ctx = vm.createContext({document:{getElementById:id=>ui[id]}});
Object.assign(ui.edgeMask,{value:'0001'});
ui.edgeX.value='31';
ui.edgeD.value='46';
for (const file of ['examples/read_boundary.js','examples/boundary-view.js']) {
  assert.ok(html.includes('src="'+file+'"'));
  vm.runInContext(fs.readFileSync(file,'utf8'),ctx);
}
const svg = ui.edgePlot.innerHTML+'\n';
assert.match(svg,/Third slot wins by 2 clocks/);
const file = 'examples/read-boundary.svg';
if (process.argv.includes('--write')) fs.writeFileSync(file,svg);
else assert.equal(fs.readFileSync(file,'utf8'),svg);
const predict = require('../examples/read_boundary.js');
for (const mask of ['1','0001']) {
  ui.edgeMask.value=mask;
  ui.edgeMask.onchange();
  for(let x=23;x<=38;x++){
    ui.edgeX.value=String(x);
    ui.edgeX.oninput();
    for(let d=1;d<=64;d++){
      ui.edgeD.value=String(d);
      ui.edgeD.oninput();
      const plot=ui.edgePlot.innerHTML;
      assert.doesNotMatch(plot,/NaN|Infinity|undefined/);
      const cells=[...plot.matchAll(/ y="(?:361|387)"[^>]*>([^<]+)<\/text>/g)].map(m=>m[1]);
      const expected=[true,false].flatMap(keep=>{
        const p=predict(x,d,mask,keep);
        return [keep?'Keep pair':'Third slot',...(p.reply===null?['Skipped','–','–']:[p.candidate,p.candidate+d,p.reply]),p.result,p.commit];
      });
      assert.deepEqual(cells,expected.map(String));
      assert.ok(ui.edgeCmd.textContent.endsWith(`--second ${x} --mask ${mask} --delay ${d} --keep`));
    }
  }
}
ui.edgeTie.onclick();
assert.match(ui.edgeSummary.textContent,/wins by 8 clocks/);
assert.match(ui.edgeSummary.textContent,/returns at 55.*returns at 51/);
ui.edgeD.value='21';
ui.edgeD.oninput();
assert.match(ui.edgeSummary.textContent,/wins by 12 clocks.*returns at 51.*returns at 55/);
ui.edgeLoss.onclick();
assert.equal(ui.edgePlot.innerHTML+'\n',svg);
console.log('2048 settings and both presets checked');
