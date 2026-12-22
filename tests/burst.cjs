const fs=require('node:fs'),vm=require('node:vm'),assert=require('node:assert/strict');
const page=fs.readFileSync('burst.html','utf8');
const ui={};
for(const [,id] of page.matchAll(/ id="(\w+)"/g))
  ui[id]={setAttribute(key,value){this[key]=value}};
ui.records.textContent=page.split('id="records">')[1].split('</script>')[0];
ui.period.value='1';
ui.copies.value='9';
vm.runInNewContext(page.split('<script>')[1].split('</script>')[0],
  {document:{getElementById:id=>ui[id]}});
const rows=JSON.parse(ui.records.textContent);
assert.deepEqual(rows.map(row=>row.join(',')),
  fs.readFileSync('examples/burst.csv','utf8').trim().split('\n').slice(1));
assert.equal(rows.length,720);
let improved=0, admitted=[0,0,0];
for(let p=1;p<=16;p++)for(let n=2;n<=16;n++){
  ui.period.value=String(p);
  ui.copies.value=String(n);
  ui.copies.oninput();
  const group=rows.filter(r=>r[0]===p&&r[1]===n);
  assert.deepEqual(group.map(r=>r[2]),['batch','alternate','slack']);
  const panels=ui.results.innerHTML.split('<article').slice(1);
  assert.equal(panels.length,3);
  for(const [j,row] of group.entries()){
    const panel=panels[j];
    if(row[3]==='late'){
      assert.ok(panel.includes('Copy '+row[4]+' would first appear at age '+row[5]));
      assert.ok(!panel.includes('Total')&&row.slice(6).every(x=>x===null));
      continue;
    }
    admitted[j]++;
    assert.ok(panel.includes('Peak wait '+row[6]+' · Total '+row[7]));
    assert.ok(panel.includes('Read '+row[8]+' reaches'));
    const line=Array.from(panel.matchAll(/<i class="(\w+)"/g),m=>m[1]==='idle'?'-':m[1]).join('');
    assert.equal(line,row[9]);
  }
  const [batch,,slack]=group;
  assert.equal(batch[3],slack[3]);
  assert.equal(batch[7],slack[7]);
  if(batch[3]==='ok'){
    assert.ok(slack[6]<=batch[6]);
    improved+=Number(slack[6]<batch[6]);
  }
}
assert.deepEqual(admitted,[45,16,45]);
assert.equal(improved,16);
for(const id of ['limit','miss','win']){
  ui[id].onclick();
  assert.equal(ui[id]['aria-pressed'],'true');
}
assert.match(ui.headline.textContent,/9 to 4/);
console.log('Checked 720 policy outcomes across 240 inputs and all presets.');
