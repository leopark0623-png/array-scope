'use strict';
const assert=require('node:assert/strict'),fs=require('node:fs'),vm=require('node:vm');
const html=fs.readFileSync(__dirname+'/../collection.html','utf8');
const ui={};
for(const [,id] of html.matchAll(/ id="(\w+)"/g))ui[id]={};
ui.work.value='mesh';
ui.filter.value='all';
ui.filter.options=[{},{},{}];
ui.chart.style={};
Object.defineProperty(ui.chart,'innerHTML',{
  set(html){
    this.children=Array.from(html.matchAll(/data-index="(\d+)" aria-label="([^"]+)"/g),
       ([_,index,label])=>({dataset:{index},label,setAttribute(k,v){this[k]=v}}));
  }
});
ui.data.textContent=html.match(/id="data">(.+?)<\/script>/)[1];
vm.runInNewContext(html.match(/<script>([\s\S]*?)<\/script>/)[1],{document:{getElementById:id=>ui[id]}});
const panels=JSON.parse(ui.data.textContent);
let count=0;
for(const [work,runs] of Object.entries(panels)){
  ui.work.value=work;
  ui.work.onchange();
  assert.equal(runs.length,work==='mesh'?156:62);
  assert.equal(ui.filter.options[2].disabled,work==='dot');
  assert.equal(ui.pick.innerHTML.match(/<option/g).length,runs.length);
  for(const [i,d] of runs.entries()){
    ui.pick.value=String(i);
    ui.pick.onchange();
    assert.equal(+ui.pos.value,d.late+1);
    assert.equal(+ui.loss.textContent,d.costs.reduce((x,y)=>x+y,0));
    assert.equal(ui.commands.textContent,d.input.replace(' greedy ',' early ')+'\n'+d.input);
    assert.equal(ui.chart.children.length,d.x.length);
    assert.equal(d.first,d.x.findIndex((x,k)=>x!==d.y[k]));
    assert.equal(d.late,d.x.findIndex((x,k)=>x<d.y[k]));
    assert.ok(ui.detail.textContent.includes('clock '+d.x[d.late]+','));
    ui.first.onclick();
    assert.equal(+ui.pos.value,d.first+1);
    ui.last.onclick();
    assert.equal(+ui.pos.value,d.x.length);
    ui.late.onclick();
    assert.equal(+ui.pos.value,d.late+1);
    for(const [k,b] of ui.chart.children.entries()){
      if(k%2)ui.chart.onclick({target:{closest:()=>b}});
      else{ui.pos.value=String(k+1);ui.pos.oninput()}
      assert.equal(b['aria-pressed'],'true');
      assert.equal(ui.chart.children.filter(c=>c['aria-pressed']==='true').length,1);
      const delta=d.y[k]-d.x[k],sign=(delta>0?'+':'')+delta;
      assert.equal(b.label,'Packet '+(k+1)+' · '+sign+' clocks');
      assert.ok(ui.point.textContent.endsWith('Reserve '+d.x[k]+' · Greedy '+d.y[k]+' · Δ '+sign));
      count++;
    }
  }
}
ui.example.onclick();
assert.equal(+ui.loss.textContent,10);
assert.equal(ui.reads.textContent,'5 / 5');
assert.equal(ui.pick.innerHTML.match(/<option/g).length,12);
ui.work.value='dot';
ui.work.onchange();
assert.equal(ui.filter.value,'all');
ui.flip.onclick();
assert.equal(ui.pick.innerHTML.match(/<option/g).length,44);
assert.equal(+ui.loss.textContent,5);
ui.work.value='mesh';
ui.work.onchange();
assert.equal(ui.pick.innerHTML.match(/<option/g).length,4);
console.log('Checked '+count+' collections across 218 paired losses');
