'use strict';
// Exercise the embedded controls without a browser. Compare against fresh C++ output.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const {execFileSync} = require('node:child_process');
const root = path.resolve(__dirname,'..');
const html = fs.readFileSync(path.join(root,'oldest.html'),'utf8');
const ui = {};
for (const [,id] of html.matchAll(/ id="(\w+)"/g)) ui[id]={};
ui.choice.selectedIndex=0;
ui.cursor.setAttribute=(k,v)=>{ui.cursor[k]=v};
ui.plot.getBoundingClientRect=()=>({width:960,left:0});
Object.defineProperty(ui.slider,'value',{
  set(n){this.t=Math.max(0,Math.min(this.max,Math.round(n)))},
  get(){return String(this.t)}
});
const cards = [0,1].map(()=>({div:{},pre:{},querySelector(k){return this[k]}}));
const document = {getElementById:id=>ui[id], querySelectorAll:key=>{
  assert.equal(key,'article');
  return cards;
}};
vm.runInNewContext(html.match(/<script>([\s\S]*?)<\/script>/)[1],{document});
let checks=0;
for (const [index,ends] of [[142,121],[127,132]].entries()){
  ui.choice.selectedIndex=index;
  ui.choice.onchange();
  assert.equal(ui.clock.textContent,'Clock 33');
  assert.ok(ui.plot.innerHTML.includes('id="cursor"'));
  const traces=ui.commands.textContent.split('\n').map((line,i)=>{
    const text=execFileSync(path.join(root,'build/watch'),{input:line+'\n',encoding:'utf8'});
    const rows=[];
    let events=[], count=0;
    for(const event of text.trim().split('\n')){
      if(event.startsWith('end ')){
        assert.equal(+event.split(' ')[1],ends[i]);
      }else if(/^(tick|reset|tail) /.test(event)){
        if(event.startsWith('reset ')) count=0;
        if(rows.length>23 && events.some(s=>s.startsWith('collect '))) count++;
        rows.push({text:[event,...events].join('\n'),count});
        events=[];
      }else events.push(event);
    }
    assert.equal(rows.length,ends[i]);
    return rows;
  });
  assert.equal(ui.slider.max,Math.max(...ends)-1);
  for(let t=0;t<=ui.slider.max;t++){
    if(t%2) ui.plot.onclick({clientX:90+820*(t+1)/(ui.slider.max+1)});
    else {ui.slider.value=t;ui.slider.oninput()}
    assert.equal(ui.clock.textContent,'Clock '+t);
    assert.equal(ui.prev.disabled,t===0);
    assert.equal(ui.next.disabled,t===ui.slider.max);
    cards.forEach((card,i)=>{
      const row=traces[i][t];
      assert.equal(card.pre.textContent,row?row.text:'Capture ended');
      assert.equal(card.div.textContent,(row?row.count:35)+' / 35 collected · '+
                   (t+1>=ends[i]?'published':'in progress'));
    });
    checks++;
  }
  ui.jump.onclick();
  ui.next.onclick();
  assert.equal(ui.clock.textContent,'Clock 34');
  ui.prev.onclick();
  assert.equal(ui.clock.textContent,'Clock 33');
}
console.log('Checked '+checks+' clock positions against four watch captures');
