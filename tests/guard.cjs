const fs=require('node:fs'),vm=require('node:vm'),assert=require('node:assert/strict');
const page=fs.readFileSync('guard.html','utf8');
const ui={};
for(const [,id] of page.matchAll(/ id="(\w+)"/g))ui[id]={};
ui.records.textContent=page.split('id="records" type="application/json">')[1].split('</script>')[0];
const {rows,faults}=JSON.parse(ui.records.textContent);
Object.assign(ui.bound,{value:'4'});
ui.delay.value=ui.mask.value='1';
vm.runInNewContext(page.split('<script>')[1].split('</script>')[0],
 {document:{getElementById:id=>ui[id]}});
const bars=()=>Array.from(ui.bars.innerHTML.matchAll(/<span>(\d+)<\/span>/g),m=>+m[1]);
assert.deepEqual(bars(),[52,97,59,52,52]);
assert.equal(rows.length,360);
const csv=fs.readFileSync('examples/guard.csv','utf8').trim().split('\n').slice(1);
assert.equal(csv.length,rows.length);
for(const [i,r] of rows.entries()){
 const [d,m,b,k,n,ref,total,delta]=r;
 assert.equal(csv[i],[d.includes(',')?'"'+d+'"':d,...r.slice(1)].join(','));
 ui.delay.value=d;ui.mask.value=m;ui.bound.value=String(b);
 ui.bound.onchange();
 assert.equal(bars()[k+1],total);
 assert.equal(bars()[0],ref);
 assert.equal(total-ref,delta);
 assert.equal(n,2<<k);
}
ui.slow.onclick();
assert.equal(ui.bound.value,'64');
ui.phase.onclick();
assert.deepEqual(bars(),[149,116,149,149,149]);
assert.match(ui.explain.textContent,/90 to zero/);
ui.fast.onclick();
assert.match(ui.headline.textContent,/52 clocks with 2 bits/);
assert.equal(faults.length,16);
assert.equal((ui.faults.innerHTML.match(/Rejected/g)||[]).length,4);
assert.match(ui.witness.textContent,/-95648/);
console.log('Checked 360 timing rows, 3 presets and the age-5 failure.');
