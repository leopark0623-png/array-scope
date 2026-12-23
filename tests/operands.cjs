'use strict';
// Run the offline controls against fresh C++ captures. This small DOM double
// checks content, input handling and synchronization, not browser layout.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const {execFileSync} = require('node:child_process');
const root = path.resolve(__dirname,'..');
const html = fs.readFileSync(path.join(root,'operands.html'),'utf8');
const pairs = JSON.parse(fs.readFileSync(path.join(root,'examples/operands.json'),'utf8'));

function element(){
  return {
    children:[], pre:{}, classList:Object.assign(new Set(),{remove:Set.prototype.delete}),
    append(child){this.children.push(child)},
    setAttribute(k,v){this[k]=v},
    getBoundingClientRect(){return {left:30,width:830}},
    querySelector(q){
      if(q==='pre')return this.pre;
      assert.equal(q,'.here');
      return this.children.find(x=>x.classList.has('here'));
    }
  };
}
const ui = {}, nav=element(), cards=[element(),element()];
for(const [,id] of html.matchAll(/ id="(\w+)"/g))ui[id]=element();
const document={
  createElement:element,getElementById:id=>ui[id],
  querySelectorAll:q=>{assert.equal(q,'article');return cards},
  querySelector:q=>{assert.equal(q,'nav');return nav}
};
vm.runInNewContext(html.match(/<script>([\s\S]*?)<\/script>/)[1],{document});
assert.equal(ui.clock.textContent,'Edge 20 / 82');
assert.equal(ui.result.textContent,'[[81920,0],[0,32512]]');
ui.next.onclick();
assert.equal(ui.clock.textContent,'Edge 21 / 82');
ui.prev.onclick();
assert.equal(ui.clock.textContent,'Edge 20 / 82');
for(const button of nav.children){
  button.onclick();
  assert.equal(ui.clock.textContent.split(' ')[1],button.textContent.split(' ')[0]);
  assert.equal(button['aria-pressed'],'true');
}
function trace(layout){
  const prefix='2 37 0111111 4 20 pool double 20 1 11 1 greedy 1 2 extra 9 mesh shift -1 overlap 1 2 shape 2 5 2 ';
  const input=prefix+layout+' data '+pairs.flat(Infinity).join(' ')+'\n';
  const lines=execFileSync(path.join(root,'build/watch'),{input,encoding:'utf8'}).trim().split('\n');
  const frames=[];
  let events=[],state='empty';
  for(const line of lines){
    if(line.startsWith('end ')){
      assert.equal(line,'end '+frames.length+' 81920 0 0 32512');
      break;
    }
    if(line.startsWith('issue '))state='live';
    if(/^(drop|take) /.test(line))state='empty';
    if(line.startsWith('reset ')&&state==='live')state='stale';
    if(!/^(tick|tail) /.test(line))events.push(line);
    if(/^(tick|tail|reset) /.test(line)){
      frames.push({state,text:events.join('\n')||'No bus event'});
      events=[];
    }
  }
  return frames;
}
const runs=[trace('0'),trace('auto')], tracks=[ui.plain,ui.auto];
assert.deepEqual(runs.map(r=>r.length),[59,83]);
for(let t=0;t<=82;t++){
  if(t%2)ui.scrub.oninput({target:{value:String(t)}});
  else tracks[t%4===0?1:0].onclick({clientX:35+10*t});
  assert.equal(ui.clock.textContent,'Edge '+t+' / 82');
  assert.equal(ui.prev.disabled,t===0);
  assert.equal(ui.next.disabled,t===82);
  cards.forEach((card,i)=>{
    const frame=runs[i][t];
    assert.equal(card.pre.textContent,frame?frame.text:'Run complete');
    assert.equal(tracks[i].children[t].className,frame?frame.state:'done');
    assert.equal(tracks[i].querySelector('.here'),tracks[i].children[t]);
    if(t===13){
      const bytes=[...card.innerHTML.matchAll(/<td class="filled">(-?\d+)<\/td>/g)].map(m=>+m[1]);
      assert.deepEqual(bytes,i?[-7,-18,3,-8]:[-7,3,-8]);
    }
    if(t===20)assert.match(card.innerHTML,/Cancelled · job 1/);
  });
}
console.log('Verified 83 synchronized edges, queue state and first split against two watch runs');
const [a,b]=pairs[2];
ui.cells.children.forEach((button,i)=>{
  button.onclick();
  let sum=0;
  const sums=a[i>>1].map((v,q)=>sum+=v*b[q][i%2]);
  assert.deepEqual([...ui.sums.innerHTML.matchAll(/<td>(-?\d+)<\/td><\/tr>/g)].map(m=>+m[1]),sums);
});
assert.equal(ui.cells.children.length,4);
console.log('Verified all 20 signed partial sums');
