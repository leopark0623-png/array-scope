const fs = require('node:fs'), vm = require('node:vm'), assert = require('node:assert/strict');
const page = fs.readFileSync('issue.html','utf8');
const ui = {};
for(const [,id] of page.matchAll(/ id="(\w+)"/g)) ui[id]={};
ui.records.textContent=page.split('id="records">')[1].split('</script>')[0];
vm.runInNewContext(page.split('<script>')[1].split('</script>')[0],
  {document:{getElementById:id=>ui[id]}});
const cases=JSON.parse(ui.records.textContent);
assert.equal(cases.length,7);
let count=0;
for(const [i,{cuts,pairs,cycles}] of cases.entries()){
  ui.scenario.value=String(i);
  ui.scenario.onchange();
  if(i===0) assert.equal(ui.finding.textContent,'Response wait -4 clk · End edge unchanged');
  if(i===1) assert.equal(ui.finding.textContent,'Response wait -1 clk · End edge +2 clk');
  if(i===6) assert.equal(ui.finding.textContent,'Response wait unchanged · End edge -2 clk');
  if(i===2) assert.ok(ui.finding.textContent.startsWith('Only Reserve'));
  assert.equal(pairs.filter(r=>r[0]===cuts.length+1).length,32);
  assert.equal(new Set(pairs.map(r=>r.slice(0,2).join())).size,pairs.length);
  for(const [j,[g,q,a,b]] of pairs.entries()){
    count++;
    ui.read.value=String(j);
    ui.read.onchange();
    assert.ok(ui.summary.textContent.includes(g<=cuts.length?'superseded':'final'));
    assert.ok(ui.summary.textContent.includes('Reserve '+cycles[0]+', Paced '+cycles[1]));
    const panels=ui.chart.innerHTML.split('<article>').slice(1);
    assert.equal(panels.length,2);
    const span=Math.max(...[a,b].map(r=>r?r[5]-r[0]:0));
    for(const [k,r] of [a,b].entries()){
      const panel=panels[k];
      if(!r){
        assert.ok(panel.includes('Not issued')&&!panel.includes('track'));
        continue;
      }
      const [s,h,f,l,w,end,action,causes]=r;
      assert.equal(s,[0,...cuts][g-1]+17+q);
      assert.equal(s+h+f+l+w,end);
      assert.equal(f,causes.length);
      assert.equal(action,g<=cuts.length&&end>=cuts[g-1]?'drop':'take');
      assert.ok(panel.includes('Issue '+(s+h+f)+' · Due '+(end-w)+' · End '+end));
      assert.ok(panel.includes((end-s)+' clocks to '+(action==='drop'?'discard':'accept')));
      const widths=Array.from(panel.matchAll(/width:([0-9.]+)%/g),m=>Number(m[1]));
      assert.deepEqual(widths,[h,f,l,w].map(v=>100*v/span));
    }
  }
}
console.log('Checked seven issue scenarios and '+count+' logical reads.');
