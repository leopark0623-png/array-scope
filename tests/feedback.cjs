const fs=require('node:fs'),vm=require('node:vm'),assert=require('node:assert/strict');
const html=fs.readFileSync('feedback.html','utf8'),ui={};
for(const [,id] of html.matchAll(/ id="([a-z]+)"/g))ui[id]={};
const buttons=Array.from({length:12},()=>({focus(){}}));
ui.grid.querySelectorAll=()=>buttons;
const ctx=vm.createContext({document:{getElementById:id=>ui[id]}});
vm.runInContext(fs.readFileSync('examples/feedback.js','utf8'),ctx);
vm.runInContext(html.split('<script>')[1].split('</script>')[0],ctx);
const {rows,waits,lower,paid}=vm.runInContext('feedback',ctx);
assert.equal(lower,479);
assert.equal(paid,482);
assert.equal(ui.base.textContent,482);
assert.equal(rows.length,60);
assert.equal(new Set(rows.map(r=>r.offset.join())).size,60);
assert.equal(rows.filter(r=>r.static>479).length,12);
assert.equal(rows.filter(r=>r.paid>479).length,5);
assert.equal(Math.max(...rows.map(r=>r.paid)),482);
assert.equal(ui.peak.textContent,479);
assert.equal(ui.miss.textContent,'0 / 60');
for(const r of rows){
  const read=Number.parseInt('001101001101'.slice(r.offset[0],r.offset[0]+3),2);
  assert.equal(r.address,2*read+r.reset%2);
  assert.equal(r.choices[waits[r.address]],r.dynamic);
  assert.ok(r.choices.every(t=>t>=460&&t<=485));
}
for(const [read,address,now,wait] of [[0,2,481,471],[3,10,476,481]]){
  const row=rows.find(r=>r.offset.join()===[read,0,4].join());
  assert.equal(row.reset,280);
  assert.equal(row.address,address);
  assert.deepEqual([...row.choices],[now,wait]);
}
const histogram={};
for(let mask=0;mask<4096;mask++){
  const table=Array.from({length:16},(_,i)=>(mask>>(i-2))&1);
  const t=rows.map(r=>r.choices[table[r.address]]);
  const [peak,n]=ctx.evaluate(table);
  assert.equal(peak,Math.max(...t));
  assert.equal(n,t.filter(x=>x>479).length);
  histogram[peak]=(histogram[peak]||0)+1;
}
assert.deepEqual(histogram,{479:4,480:4,481:56,482:448,483:1536,484:2048});
assert.match(ui.coverage.textContent,/Only 4 of 4,096/);
for(const [n,b] of buttons.entries()){
  ui.optimal.onclick();
  ui.inspect.value=String(n+2);
  ui.inspect.onchange();
  assert.equal(ui.title.textContent,'Address '+(n+2));
  assert.equal((ui.chart.innerHTML.match(/class="track"/g)||[]).length,10);
  b.onclick();
  const t=rows.map(r=>r.choices[waits[r.address]^Number(r.address===n+2)]);
  assert.equal(ui.peak.textContent,Math.max(...t));
  assert.equal(ui.miss.textContent,t.filter(v=>v>479).length+' / 60');
}
ui.now.onclick();
assert.equal(ui.peak.textContent,483);
ui.wait.onclick();
assert.equal(ui.peak.textContent,484);
console.log('Retry controller checked all 4096 tables and 12 cell edits');
