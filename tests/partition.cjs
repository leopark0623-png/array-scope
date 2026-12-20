const fs=require('node:fs'),vm=require('node:vm'),assert=require('node:assert/strict');
const html=fs.readFileSync('partition.html','utf8'), ui={};
for(const [,id] of html.matchAll(/ id="([a-z]+)"/g)) ui[id]={};
ui.budgets.children=Array.from({length:4},()=>({setAttribute(k,v){this[k]=v}}));
ui.cost.value='3';
const context=vm.createContext({document:{getElementById:id=>ui[id]}});
vm.runInContext(fs.readFileSync('examples/partition.js','utf8'),context);
vm.runInContext(html.split('<script>')[1].split('</script>')[0],context);
assert.equal(ui.fixed.textContent,'466 clocks');
assert.equal(ui.flex.textContent,'448 clocks');
ui.pin.checked=true;
ui.pin.onchange();
assert.equal(ui.flex.textContent,'310 clocks');
assert.match(ui.reason.textContent,/never runs/);
let count=0,bad=0;
for(const [i,s] of vm.runInContext('study',context).entries()){
  ui.budgets.children[i].onclick();
  assert.equal(ui.budgets.children[i]['aria-pressed'],true);
  for(const [cost,pair] of s.rows.entries()){
    ui.cost.value=String(cost);
    ui.cost.oninput();
    for(const [k,r] of pair.entries()){
      ui.pin.checked=Boolean(k);
      ui.pin.onchange();
      assert.equal(ui.flex.textContent,r.cycles+' clocks');
      assert.match(ui.chart.innerHTML,/<polyline/);
      const wrong=r.writes!==322 || r.output!==112;
      assert.equal(ui.verdict.className==='warn',wrong);
      if(wrong) bad++;
      if(!k) assert.ok(r.cycles<=s.fixed.cycles && !wrong);
      const widths=[...ui.tracks.innerHTML.matchAll(/width:([\d.-]+)%/g)].map(m=>Number(m[1]));
      assert.equal(widths.length,12);
      assert.ok(widths.every(n=>n>=0));
      assert.ok(Math.abs(widths.slice(6).reduce((a,b)=>a+b,0)*4.8-r.cycles)<1e-6);
      count++;
    }
  }
}
assert.equal(count,200);
assert.equal(bad,46);
console.log('Verified',count,'layout views including',bad,'mismatched workloads');
