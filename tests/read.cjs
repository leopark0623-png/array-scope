'use strict';
// Exercise the offline controls against every recorded beat and receiver event.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const html = fs.readFileSync(path.join(__dirname,'../read.html'),'utf8');
function element() {
  return {children:[],replaceChildren(){this.children=[]},append(x){this.children.push(x)},
    setAttribute(k,v){this[k]=v},getBoundingClientRect(){return {left:0}},
    querySelector(){return this.children.find(x=>x.className.includes(' here'))},
    clientWidth:350,scrollLeft:0};
}
const ui = Object.fromEntries(Array.from(html.matchAll(/ id="(\w+)"/g), m=>[m[1],element()]));
ui.samples.textContent = html.match(/type="application\/json">([\s\S]*?)<\/script>/)[1];
const data = JSON.parse(ui.samples.textContent);
const masks = Array.from(html.matchAll(/data-mask="(\d+)"/g),m=>({...element(),dataset:{mask:m[1]}}));
assert.deepEqual(masks.map(x=>x.dataset.mask).sort(),Object.keys(data).sort());
ui.cursor.value = '70';
const document = {createElement:element,getElementById:id=>ui[id],querySelectorAll:()=>masks};
require('node:vm').runInNewContext(html.match(/<script>([\s\S]*?)<\/script>/)[1],{document});
assert.match(ui.sdetail.innerHTML,/Read 0 copy discarded/);
assert.match(ui.pdetail.innerHTML,/Read 5 accepted/);
assert.match(ui.lead.textContent,/Packed publishes 3 clocks/);
for (const button of masks) {
  button.onclick();
  const mask = button.dataset.mask;
  assert.equal(button['aria-pressed'],'true');
  assert.equal(masks.filter(x=>x['aria-pressed']==='true').length,1);
  const r = data[mask];
  for (const name of ['sideband','packed']) {
    assert.ok(ui[name].innerHTML.includes('<strong>'+r[name].clocks+'</strong>'));
  }
  for (let t=58;t<=78;t++) {
    ui.cursor.value = String(t);
    ui.cursor.oninput();
    assert.equal(ui.clock.textContent,'Clock '+t);
    assert.equal(ui.prev.disabled,t===58);
    assert.equal(ui.next.disabled,t===78);
    const column = ui.grid.children.filter(x=>x.className.includes(' here'));
    const expected = [t,mask[t%mask.length]];
    for (const row of [r.sideband,r.packed]) {
      for (const entries of [row.beats,row.responses]) {
        expected.push(entries.find(x=>x[0]===t)?.[1] ?? '·');
      }
    }
    assert.deepEqual(column.map(x=>x.textContent),expected);
  }
  ui.prev.onclick();
  assert.equal(ui.clock.textContent,'Clock 77');
  ui.next.onclick();
  assert.equal(ui.clock.textContent,'Clock 78');
  ui.grid.children[1].onclick();
  assert.equal(ui.clock.textContent,'Clock 58');
}
console.log('Checked 105 READY columns across five matched pairs');
