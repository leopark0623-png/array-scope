'use strict';
const assert=require('node:assert/strict');
const fs=require('node:fs'),vm=require('node:vm');
const html=fs.readFileSync(__dirname+'/../pool_guard.html','utf8');
const ui={};
for(const [,id] of html.matchAll(/ id="(\w+)"/g))ui[id]={};
ui.cases.textContent=html.match(/id="cases">(.+?)<\/script>/)[1];
const ctx={document:{getElementById:id=>ui[id]}};
vm.runInNewContext(html.match(/<script>([\s\S]*?)<\/script>/)[1],ctx);
const cases=JSON.parse(ui.cases.textContent);
assert.equal(cases.length,5);
let frames=0;
cases.forEach(({focus,runs},i)=>{
  ui.choices.onclick({target:{dataset:{i:String(i)}}});
  const end=Math.max(...runs.map(r=>r.edges.length));
  assert.equal(ui.clock.max,end-1);
  assert.equal(ui.clock.value,focus);
  for(let t=0;t<end;t++){
    ui.clock.oninput({target:{value:String(t)}});
    assert.equal(ui.prev.disabled,t===0);
    assert.equal(ui.next.disabled,t===end-1);
    const cards=ui.cards.innerHTML.split('<article>').slice(1);
    assert.equal(cards.length,2);
    runs.forEach((r,j)=>{
      const s=cards[j];
      assert.ok(s.includes('Publish '+r.commit+' · Drain '+r.edges.length));
      assert.ok(s.includes('aria-current="true" data-t="'+t+'"'));
      assert.ok(s.includes(r.command));
      assert.doesNotMatch(s,/undefined|NaN/);
      for(const k of ['credit','address','reuse'])
        assert.ok(s.includes('>'+r.edges.flat().filter(x=>x==='wait '+k).length+'</strong>'+k));
      if(!r.edges[t])assert.ok(s.includes('Port drained'));
      else for(const v of r.edges[t]){
        const [k,a,b,c,,x,,y]=v.split(' ');
        if(k==='wait')assert.ok(s.includes('Blocked by'));
        else if(k==='reset')assert.ok(s.includes('Reset ·'));
        else assert.ok(s.includes(a+'.'+b+' #'+c+(x?' · ('+x+', '+y+')':'')));
      }
    });
    frames++;
  }
  ui.focusEdge.onclick();
  assert.equal(ui.clock.value,focus);
  ui.next.onclick();ui.prev.onclick();assert.equal(ui.clock.value,focus);
});
ctx.choose(0);
assert.match(ui.cards.innerHTML,/Hold copy<\/b> · 1.0 #0 · \(-126, 125\).*Issue<\/b> · 1.0 #0/);
ui.cards.onclick({target:{dataset:{t:'18'}}});
assert.match(ui.cards.innerHTML,/Discard copy<\/b> · 1.0 #0/);
ctx.draw(23);
assert.match(ui.cards.innerHTML,/Take<\/b> · 1.0 #0 · \(-15, 68\)/);
console.log('Verified '+frames+' clock positions across five paired guard replays');
