'use strict';
const assert=require('node:assert/strict');
const fs=require('node:fs');
const vm=require('node:vm');
const html=fs.readFileSync('duplex.html','utf8');
const ui=Object.fromEntries(Array.from(html.matchAll(/ id="(\w+)"/g), m=>[m[1],{clientWidth:360}]));
ui.mode.value='shared';
ui.gap.value='2';
ui.cursor.value='6';
const context={document:{getElementById:id=>ui[id]}};
vm.runInNewContext(fs.readFileSync('examples/duplex-data.js','utf8')+html.split('<script>')[1].split('</script>')[0]+'\nthis.rows=duplex;',context);
assert.match(ui.detail.textContent,/Clock 6 .*Sent B on tag 1/);
const svg=ui.chart.innerHTML+'\n';
assert.match(svg,/>B0<\/text>/);
assert.match(svg,/>B1<\/text>/);
if(process.argv.includes('--write'))fs.writeFileSync('examples/duplex.svg',svg);
else assert.equal(fs.readFileSync('examples/duplex.svg','utf8'),svg);
let count=0, ticks=0;
for(const key of Object.keys(context.rows).filter(k=>k!=='fault')){
  ui.mode.value=key.slice(0,-1);
  ui.gap.value=key.at(-1);
  ui.mode.onchange();
  const rows=context.rows[key];
  assert.equal(ui.choice.innerHTML.match(/<option/g).length,rows.length);
  for(const [i,row] of rows.entries()){
    count++;
    ui.choice.value=String(i);
    ui.choice.onchange();
    assert.ok(ui.range.textContent.includes('at '+(row.events.length-1)+'.'));
    assert.ok(ui.bits.textContent.includes(row.grants));
    assert.equal(row.result,-16256);
    for(const [t,e] of row.events.entries()){
      ticks++;
      ui.cursor.value=String(t);
      ui.cursor.oninput();
      assert.ok(ui.strip.innerHTML.includes('aria-current="true">'+t+'<b>'+row.grants[t%row.grants.length]+'</b>'+e[0]));
      assert.doesNotMatch(ui.detail.textContent,/undefined|NaN/);
      if(e[0]==='G' && e[3]>=0)
        assert.ok(ui.detail.textContent.includes((e[4]?'Sent':'Held')+' '+(e[2]?'B':'A')+' on tag '+e[3]));
    }
  }
}
ui.jump.onclick();
assert.match(ui.detail.textContent,/Clock 5 .*Held B on tag 1 .*Accepted tag 0/);
console.log(count,'legal traces and',ticks,'cursor positions checked');
