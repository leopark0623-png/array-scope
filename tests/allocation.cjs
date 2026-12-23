'use strict';
const assert=require('node:assert/strict');
const fs=require('node:fs'),vm=require('node:vm');
const html=fs.readFileSync(__dirname+'/../allocation.html','utf8');
const ui={};
for(const [,id] of html.matchAll(/ id="(\w+)"/g))ui[id]={};
ui.cases.textContent=html.match(/id="cases">(.+?)<\/script>/)[1];
const ctx={document:{getElementById:id=>ui[id]}};
vm.runInNewContext(html.match(/<script>([\s\S]*?)<\/script>/)[1],ctx);
const cases=JSON.parse(ui.cases.textContent);
assert.equal(cases.length,6);
let frames=0;
cases.forEach(({runs,clock},i)=>{
  ui.choices.onclick({target:{dataset:{i:String(i)}}});
  const end=Math.max(...runs.map(r=>r.edges.length));
  assert.equal(ui.clock.max,end-1);
  for(let t=0;t<end;t++){
    ui.clock.oninput({target:{value:String(t)}});
    assert.equal(ui.prev.disabled,t===0);
    assert.equal(ui.next.disabled,t===end-1);
    const cards=ui.cards.innerHTML.split('<article>').slice(1);
    assert.equal(cards.length,4);
    runs.forEach((r,j)=>{
      const event=t>=r.edges.length?'Complete':r.edges[t].join(' · ')||'No bus event';
      assert.ok(cards[j].includes('>'+event+'</div>'));
      assert.ok(cards[j].includes('Publish '+r.commit+' · Drain complete '+r.edges.length));
      assert.equal((cards[j].match(/class="slot /g)||[]).length,j===3?6:4);
      if(t===end-1)assert.equal((cards[j].match(/class="slot free"/g)||[]).length,j===3?6:4);
    });
    frames++;
  }
  ui.focusEdge.onclick();
  assert.equal(ui.clock.value,clock);
  ui.prev.onclick();assert.equal(ui.clock.value,clock-1);
  ui.next.onclick();assert.equal(ui.clock.value,clock);
});
assert.deepEqual(Array.from(ctx.states(cases[0].runs[2],4)[12]),['stale','stale','stale','live']);
assert.deepEqual(Array.from(ctx.states(cases[1].runs[2],4)[13]),Array(4).fill('stale'));
assert.throws(()=>ctx.states({edges:[['issue 0.0'],['reset'],['issue 0.0']]},4),/Illegal/);
console.log('Checked '+frames+' clock positions across four schedules');
