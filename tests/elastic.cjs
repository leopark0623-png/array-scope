'use strict';
const assert = require('node:assert/strict');
const read = file => require('node:fs').readFileSync(require('node:path').join(__dirname,'..',file),'utf8');
const html = read('elastic.html');
const source = read(html.match(/<script src="([^"]+)"/)[1]);
function element(){
  return {children:[],appendChild(x){this.children.push(x);},
    set textContent(x){this.children=[];this.text=String(x);},
    get textContent(){return this.text;}, setAttribute(k,v){this[k]=v;}};
}
const ui = Object.fromEntries(Array.from(html.matchAll(/ id="(\w+)"/g),m=>[m[1],element()]));
const document = {createElement:element,getElementById:k=>ui[k]};
const cases = require('node:vm').runInNewContext(
  source+'\n'+html.match(/<script>([\s\S]*?)<\/script>/)[1]+'\ncaptures',{document});
let count=0;
assert.equal(cases.length,4);
for(const [i,c] of cases.entries()){
  ui.tabs.children[i].onclick();
  assert.equal(ui.tabs.children[i]['aria-pressed'],'true');
  for(const jump of ui.jumps.children){
    jump.onclick();
    assert.equal(jump.textContent,'Clock '+ui.edge.value);
  }
  assert.equal(+ui.edge.max,Math.max(...c.pair.map(x=>x.rows.length))-1);
  ui.edge.value='0';
  ui.edge.oninput({target:ui.edge});
  assert(ui.prev.disabled);
  for(let t=0;t<=+ui.edge.max;t++){
    assert.equal(+ui.edge.value,t);
    for(const [j,run] of c.pair.entries()){
      const row=run.rows[t],card=ui.grid.children[j].children;
      assert.equal(card[3].textContent,row?row[2].join('\n')||'No transfers':'Trace complete');
      if(j)assert.equal(card[2].textContent,'Stage  |  '+(row&&row[1]||'empty'));
    }
    count++;
    if(t<+ui.edge.max)ui.next.onclick();
  }
  assert(ui.next.disabled);
  ui.prev.onclick();
  assert.equal(+ui.edge.value,+ui.edge.max-1);
}
assert.equal(count,372);
console.log(count,'paired response clocks');
