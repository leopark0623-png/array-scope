'use strict';
const fs=require('node:fs'),vm=require('node:vm'),assert=require('node:assert/strict');
const read=p=>fs.readFileSync(p,'utf8');
const html=read('return-lane.html');
const nodes=new Map([...html.matchAll(/ id="(\w+)"/g)].map(m=>[m[1],{}]));
const get=id=>nodes.get(id);
const scripts=[...html.matchAll(/<script src="(examples\/clean_pair[^"]*)"/g)].map(m=>read(m[1]));
assert.equal(scripts.length,2);
get('reuseStep').value=html.match(/id="reuseStep" type="range" min="1" max="6" value="(\d+)"/)[1];
const grid=vm.runInNewContext(scripts.join('\n')+'\nreuseGrid',{document:{getElementById:get}});
const plot=()=>get('reusePlot').innerHTML;
assert.equal(grid.length,18);
assert.match(plot(),/W2 skipped to keep W1 at 39, reload at 41/);
assert.match(plot(),/W2 saved at 39, reused at 41/);
const file='examples/clean_pair.svg';
if(process.argv.includes('--write')) fs.writeFileSync(file,plot()+'\n');
assert.equal(read(file),plot()+'\n');
const csv=new Map();
for(const lane of ['rr','rr-all']) {
  for(const row of read('examples/clean_pair-'+lane+'.csv').trim().split('\n').slice(1)) {
    const parts=row.split(',');
    csv.set(parts.slice(0,4).join(','),parts.slice(4,7));
  }
}
assert.equal(csv.size,2976);
grid.forEach(({lane,mask,delay,runs},i)=>{
  get('reuseCase').value=String(i);
  get('reuseCase').onchange();
  runs.forEach((r,n)=>{
    const policy=['retain','first','unused'][n];
    assert.deepEqual(csv.get([lane,mask,delay,policy].join(',')),
      [String(r.clocks),String(r.reads),r.uses.map(u=>u[3]).join('')]);
  });
  for(let k=0;k<6;k++) {
    get('reuseStep').value=String(k+1);
    get('reuseStep').oninput();
    assert.ok(plot().includes('Use '+(k+1)+'    /    Output words '+runs[0].uses[k][1]));
    assert.ok(!/NaN|undefined/.test(plot()));
    for(const r of runs) {
      const [t,,w,src]=r.uses[k];
      assert.ok(plot().includes(src+' · W'+w));
      assert.ok(get('reuseInfo').textContent.includes(' at '+t+'.'));
    }
  }
});
for(const [id,phrase] of [['reuseWin','26 clocks fewer'],['reuseLoss','2 clocks more'],['reuseEdge','15 clocks fewer']]) {
  get(id).onclick();
  assert.ok(plot().includes(phrase));
}
console.log('108 writer selections, 3 presets, 2976 CSV rows and SVG snapshot checked');
