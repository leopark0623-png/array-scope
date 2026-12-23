'use strict';
// Run the actual event handlers against a minimal DOM, without a network or browser.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const read = p => fs.readFileSync(path.join(__dirname,'..',p),'utf8');
const html = read('rolling.html');
const source = read(html.match(/<script src="([^"]+)"/)[1]);
const data = JSON.parse(source.split(' = ')[1].trim().slice(0,-1));
function element() {
  return {style:{},children:[], append(x){ this.children.push(x); },
    replaceChildren(){ this.children=[]; }, setAttribute(k,v){ this[k]=v; }};
}
const ui = Object.fromEntries(Array.from(html.matchAll(/ id="(\w+)"/g), m=>[m[1],element()]));
const names = Array.from(html.matchAll(/<option value="(\w+)"/g),m=>m[1]);
assert.deepEqual([...names].sort(),Object.keys(data.cases).sort());
ui.scenario.value=names[0];
const document = {createElement:element,getElementById:id=>ui[id]};
require('node:vm').runInNewContext(source+'\n'+html.match(/<script>([\s\S]*?)<\/script>/)[1],{document});
assert.equal(ui.cursor.value,17);
assert.equal(ui.newCount.textContent,'22,320 pairs');
let total=0;
for(const name of names){
  ui.scenario.value=name;
  ui.scenario.onchange();
  const start=ui.cursor.value;
  ui.next.onclick();
  assert.equal(ui.cursor.value,start+1);
  ui.prev.onclick();
  assert.equal(ui.cursor.value,start);
  const c=data.cases[name], traces=[c.greedy,c.rolling];
  const n=Math.max(...traces.map(x=>x.rows.length));
  assert.equal(ui.cursor.max,n-1);
  for(let i=0;i<n;i++){
    ui.cursor.value=String(i);
    ui.cursor.oninput();
    assert.equal(ui.prev.disabled,i===0);
    assert.equal(ui.next.disabled,i===n-1);
    assert.match(ui.clock.textContent,new RegExp('CLOCK '+i+' /'));
    const reset=traces.some(x=>x.rows[i]?.includes('reset '+i));
    assert.equal(ui.ready.textContent,reset?'RESET · no transfer':
      'READY '+c.mask[i%c.mask.length]+'  ·  mask '+c.mask);
    traces.forEach((x,j)=>{
      const lane=ui.lanes.children[2*j+1].children;
      assert.equal(lane.length,n);
      assert.equal(lane.filter(a=>a.className.includes('selected')).length,1);
      assert.match(lane[i].className,/selected/);
      const raw=ui.detail.children[j].children[2].textContent;
      assert.equal(raw,x.rows[i]?.join('\n')||'Capture ended');
      if(i===17 && name==='collision') {
        assert.match(raw,j===0?/^beat 1 1\nhold /:/^beat 1 1\nhold-copy /);
        assert.match(lane[i].className,/held/);
      }
    });
    total++;
  }
  ui.focus.onclick();
  assert.equal(ui.cursor.value,start);
}
console.log('Checked',total,'clock positions across',names.length,'policy comparisons');
