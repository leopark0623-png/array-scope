'use strict';
const fs = require('node:fs'), vm = require('node:vm'), assert = require('node:assert/strict');
const read = path => fs.readFileSync(path,'utf8');
const html = read('return-lane.html');
const nodes = new Map([...html.matchAll(/ id="(order\w+)"/g)].map(m=>[m[1],{}]));
const get = id => nodes.get(id);
const scripts = [...html.matchAll(/<script src="(examples\/tail_order[^"]*)"/g)].map(m=>read(m[1]));
assert.equal(scripts.length,2);
const rows = vm.runInNewContext(scripts.join('\n')+'\ntailOrder',{document:{getElementById:get}});
const plot = () => get('orderPlot').innerHTML;
assert.equal(rows.length,4);
assert.match(get('orderInfo').textContent,/unused · K from W2 at 66/);
const file = 'examples/tail_order.svg';
if(process.argv.includes('--write')) fs.writeFileSync(file,plot()+'\n');
assert.equal(read(file),plot()+'\n');
let selections = 0;
rows.forEach(({runs},i) => {
  get('orderCase').value = String(i);
  get('orderCase').onchange();
  const count = runs[0][0].steps.length;
  assert.equal(get('orderStep').max,String(count));
  for(let k=0;k<count;k++) {
    get('orderStep').value = String(k+1);
    get('orderStep').oninput();
    assert.ok(plot().includes('Column '+(k+1)+'    ·'));
    assert.doesNotMatch(plot(),/undefined|NaN|null/);
    for(const {steps,reads,clocks} of runs.flat()) {
      const [op,,,t,id,delay,receipt] = steps[k];
      assert.ok(get('orderInfo').textContent.includes(' at '+t+' ('));
      if(id!==null) assert.ok(get('orderInfo').textContent.includes(
        'tag '+id+', delay '+delay+', return '+receipt));
      assert.ok(plot().includes('>'+op+'</text>'));
      for(const value of [reads,clocks]) assert.ok(plot().includes('>'+value+'</text>'));
    }
    selections++;
  }
});
get('orderFlip').onclick();
assert.match(plot(),/Alternating delays/);
get('orderTail').onclick();
assert.match(plot(),/Tail first/);
let flips = [0,0], totals = [[0,0,0],[0,0,0]];
for(const mask of ['1','0001','00011']) {
  const lines = read('examples/tail_order-'+mask+'.csv').trim().split('\n').slice(1);
  assert.equal(lines.length,2400);
  for(let i=0;i<400;i++) {
    const data = lines.slice(6*i,6*i+6).map((line,j)=>{
      const [m,a,b,rule,p,bytes,clocks,sources] = line.split(',');
      assert.deepEqual([m,+a,+b,rule,p],[mask,1+Math.floor(i/20),1+i%20,
        j<3?'serial':'logical',['retain','first','unused'][j%3]]);
      assert.match(sources,/^[YRK]{6}$/);
      assert.equal(+bytes,[...sources].reduce((sum,s,k)=>sum+(s==='R'?(k%3===2?4:8):0),0));
      if(mask==='1' && i===10) {
        const row = rows[1].runs[j<3?1:0][j%3];
        assert.deepEqual([+bytes,+clocks,sources],[row.reads,row.clocks,
          row.steps.map(s=>s[0]).join('').replaceAll('W','')]);
      }
      return [+bytes,+clocks,sources];
    });
    if(i%21===0) assert.deepEqual(data.slice(0,3),data.slice(3));
    for(const k of [0,1]) {
      const diff = [0,3].map(j=>Math.sign(data[j+2][k]-data[j][k]));
      if(diff[0]*diff[1]<0) flips[k]++;
      if(!k) diff.forEach((x,b)=>totals[b][1+x]++);
    }
  }
}
assert.deepEqual(flips,[240,304]);
assert.deepEqual(totals,[[881,173,146],[942,155,103]]);
console.log(selections,'selections, 7200 runs, strict reversals in bytes and clocks',flips);
