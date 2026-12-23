'use strict';
// Exercise the offline controls and compare the selected row to each saved
// capture. DOM double only. The Python study rebuilds the captures from C++.
const assert = require('node:assert/strict');
const html = require('node:fs').readFileSync(require('node:path').join(__dirname,'../holds.html'),'utf8');
function element(){
  return {children:[],dataset:{},replaceChildren(){this.children=[]},append(x){this.children.push(x)}};
}
const ui = {};
for(const [,id] of html.matchAll(/ id="(\w+)"/g))ui[id]=element();
ui.runs.textContent=html.split('type="application/json">')[1].split('</script>')[0];
ui.scale.value='1';
ui.mode.value='pulse';
const document={createElement:element,getElementById:id=>ui[id]};
require('node:vm').runInNewContext(html.match(/<script>([\s\S]*?)<\/script>/)[1],{document});
const current=()=>ui.body.children.filter(tr=>tr.dataset.now==='true');
assert.equal(ui.guard.textContent,'Rejected at 42');
assert.equal(ui.result.textContent,'1031 · clean 1031');
assert.equal(current()[0].children[6].textContent,'-16 1');
ui.prev.onclick();
assert.equal(current()[0].children[6].textContent,'-15 1');
ui.next.onclick();
ui.next.onclick();
assert.equal(current()[0].children[6].textContent,'-15 1');
assert.equal(current()[0].children[2].textContent,'take');
let count=0;
const keys=new Set();
for(const r of JSON.parse(ui.runs.textContent)){
  keys.add(r.mode+r.scale);
  ui.scale.value=String(r.scale);
  ui.mode.value=r.mode;
  ui.mode.onchange();
  assert.equal(ui.body.children.length,7);
  const guard={pulse:42,reset:19,late:42}[r.mode];
  const clean=r.scale?1031:1046;
  const value=clean-(r.scale&&['stable','late'].includes(r.mode)?1:0);
  assert.equal(ui.guard.textContent,guard?'Rejected at '+guard:'Published '+value);
  assert.equal(ui.result.textContent,value+' · clean '+clean);
  ui.reset.onclick();
  assert.equal(ui.slider.value,18);
  assert.equal(current()[0].children[2].textContent,'reset');
  ui.jump.onclick();
  if(r.changed.length)assert.equal(ui.slider.value,r.changed[0]);
  for(const v of r.trace){
    ui.slider.value=String(v.edge);
    ui.slider.oninput();
    const here=current();
    assert.equal(here.length,1);
    const cells=here[0].children;
    assert.equal(cells[0].textContent,v.edge);
    assert.equal(cells[6].dataset.bad==='true',r.changed.includes(v.edge));
    const values=[];
    for(let i=4;i<v.packet.length;i+=2)values.push(v.packet[i]);
    assert.equal(cells[6].textContent,values.join(' ')||'—');
    assert.equal(ui.prev.disabled,v.edge===0);
    assert.equal(ui.next.disabled,v.edge===r.trace.length-1);
    count++;
  }
  ui.finish.onclick();
  ui.next.onclick();
  assert.equal(ui.slider.value,r.trace.length-1);
}
assert.equal(keys.size,12);
assert.equal(count,538);
console.log('Verified',count,'edge selections across',keys.size,'response captures');
