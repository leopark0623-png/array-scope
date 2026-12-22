const fs=require('node:fs'),vm=require('node:vm'),assert=require('node:assert/strict');
const page=fs.readFileSync('echo.html','utf8');
const ui={};
for(const [,id] of page.matchAll(/ id="(\w+)"/g))
 ui[id]={setAttribute(key,v){this[key]=v}};
ui.records.textContent=page.split('id="records">')[1].split('</script>')[0];
ui.period.value='4';
vm.runInNewContext(page.split('<script>')[1].split('</script>')[0],
 {document:{getElementById:id=>ui[id]}});
const rows=JSON.parse(ui.records.textContent);
const csv=fs.readFileSync('examples/echo.csv','utf8').trim().split('\n').slice(1);
assert.equal(rows.length,192);
assert.deepEqual(rows.map(row=>row.join(',')),csv);
for(let p=1;p<=64;p++){
 ui.period.value=String(p);
 ui.period.oninput();
 assert.equal(ui.penalty.textContent,'+'+p+' to commit');
 assert.equal(ui.tail.textContent,'+'+Math.max(0,p-2)+' after commit');
 const groups=ui.lines.innerHTML.split('aria-hidden="true">').slice(1);
 assert.equal(groups.length,3);
 for(let i=0;i<3;i++){
  const cells=Array.from(groups[i].matchAll(/<i class="(\w*)"/g),m=>m[1]);
  assert.equal(cells.filter(x=>!x).length,32);
  assert.equal(cells.indexOf('copy'),[-1,1,32][i]);
  const row=rows[3*(p-1)+i];
  assert.ok(ui.lines.innerHTML.includes(row[5]+' clocks / quiet '+row[7]));
 }
}
for(const id of ['full','max','sixteen','four']){
 ui[id].onclick();
 assert.equal(ui[id]['aria-pressed'],'true');
}
assert.match(ui.hold.textContent,/discarded at 22/);
console.log('Verified 192 shared-port captures and all presets.');
