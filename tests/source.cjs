'use strict';
// DOM double for local controls. Compare each selection to a C++ replay fixture.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const html = fs.readFileSync(path.join(__dirname,'../source.html'),'utf8');
const examples = require('../examples/source_faults.json');
function element(){
  return {children:[], replaceChildren(){this.children=[]},append(x){this.children.push(x)},
          setAttribute(k,v){this[k]=v}};
}
const ui = Object.fromEntries(Array.from(html.matchAll(/ id="(\w+)"/g), m=>[m[1],element()]));
ui.data.textContent=html.match(/id="data">([\s\S]*?)<\/script>/)[1];
ui.mode.value='balance';
const document={createElement:element,getElementById:id=>ui[id]};
require('node:vm').runInNewContext(html.match(/<script>([\s\S]*?)<\/script>/)[1],{document});
assert.equal(ui.result.textContent,'C = [14]');
assert.deepEqual(ui.rows.children.map(tr=>tr.children[4].textContent),['+2','-2']);
const names=Array.from(html.matchAll(/<option value="(\w+)"/g),m=>m[1]);
assert.deepEqual(names,Object.keys(examples));
let n=0;
for(const name of names){
  const r=examples[name].report;
  ui.mode.value=name;
  ui.mode.onchange();
  assert.equal(ui.steps.children.length,r.samples.length);
  assert.equal(ui.terms.hidden,!r.terms.length);
  assert.equal(ui.rows.children.length,r.terms.length);
  assert.equal(ui.result.textContent,'C = ['+r.product.join(', ')+']');
  assert.ok(ui.status.textContent.includes('clock '+r.publication+' · '+r.changes.length+' changed'));
  for(const [i,s] of r.samples.entries()){
    const b=ui.steps.children[i];
    b.onclick();
    assert.equal(b.textContent,s.edge+' · '+s.event);
    assert.equal(b['aria-pressed'],'true');
    assert.equal(ui.steps.children.filter(x=>x['aria-pressed']==='true').length,1);
    assert.ok(ui.byte.textContent.includes(s.expected+' → '+s.observed));
    assert.ok(ui.location.textContent.includes('issued '+s.issued+' · lane '+s.lane));
    assert.equal(ui.location.textContent.includes('after publication'),s.tail);
    n++;
  }
}
console.log('Checked',names.length,'replays and',n,'sample selections');
