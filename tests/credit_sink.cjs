'use strict';
const assert = require('node:assert/strict');
const read = file => require('node:fs').readFileSync(require('node:path').join(__dirname,'..',file),'utf8');
const html = read('credit-sink.html');
const source = Array.from(html.matchAll(/<script src="([^"]+)"/g),m=>read(m[1])).join('\n');
function element(){
  return {children:[],appendChild(x){this.children.push(x);},
    set textContent(x){this.children=[];this.text=String(x);},
    get textContent(){return this.text;}, setAttribute(k,v){this[k]=v;}};
}
const ui = Object.fromEntries(Array.from(html.matchAll(/ id="(\w+)"/g),m=>[m[1],element()]));
const document = {createElement:element,getElementById:k=>ui[k]};
const cases = require('node:vm').runInNewContext(
  source+'\n'+html.match(/<script>([\s\S]*?)<\/script>/)[1]+'\nruns',{document});
assert.equal(cases.length,10);
let count=0;
for(const [i,pair] of cases.entries()){
  ui.choices.children[i].onclick();
  assert.equal(ui.choices.children[i]['aria-pressed'],'true');
  for(const button of ui.jumps.children){
    button.onclick();
    assert.equal(button.textContent,'Clock '+ui.clock.value);
  }
  const n=Math.max(...pair.map(r=>r.frames.length));
  assert.equal(+ui.clock.max,n-1);
  for(const run of pair)assert(ui.commands.textContent.includes(run.command));
  ui.clock.oninput({target:{value:0}});
  assert(ui.prev.disabled);
  for(let t=0;t<n;t++){
    assert.equal(+ui.clock.value,t);
    for(const [j,run] of pair.entries()){
      const frame=run.frames[t],card=ui.cards.children[j].children;
      assert.equal(card[3].children.length,n);
      assert.equal(card[3].children[t].className,'selected');
      if(frame){
        const [op,used,free,pending,arrived,events]=frame;
        assert.equal(used+free+pending,3);
        assert(pending<=run.sink[0] && arrived<=run.sink[1]);
        const open=run.sink[2][t%run.sink[2].length]==='1';
        assert(open || !arrived);
        assert(card[4].textContent.includes(open?'open':'closed'));
        assert(card[4].textContent.endsWith('Arrived '+arrived));
        assert(card[5].textContent.endsWith('Pending '+pending));
        if(run.pins){
          const other=pair[1-j].pins[t],sample=run.pins[t];
          assert(card[7].textContent.startsWith('VALID '+sample.split(',')[2]));
          assert.equal(card[7].className.includes('different'),other!==undefined && sample!==other);
          assert.equal(card[7].textContent.includes('No offer'),sample.split(',')[2]==='0');
          if(events.includes('wait reuse')){
            const states=card[8].textContent.split(' · ');
            assert.equal(states.length,4);
            assert(states.some(x=>x.includes('opens')));
            assert(states.every(x=>x.endsWith('busy')||Number(x.split('opens ')[1])>t));
            if(i===6 && j===1 && t===170)
              assert.equal(states.join(', '),'0/0/0 opens 171, 0/1/1 opens 179, 1/0/1 opens 175, 1/1 busy');
          }
          if(run.bursts.length){
            assert(card[0].textContent.includes('PEAK AT '+run.bursts.join(', ')));
            if(arrived>1)assert(run.bursts.includes(t));
          }
        }
        assert.equal(card[6].textContent,events.join('\n')||'No packet events');
      }else assert.equal(card[6].textContent,'Port idle');
    }
    ui.next.onclick();
    count++;
  }
  assert(ui.next.disabled);
  const bar=ui.cards.children[1].children[3];
  bar.getBoundingClientRect=()=>({left:20,width:100});
  bar.onclick({clientX:70});
  assert.equal(+ui.clock.value,Math.floor(n/2));
  ui.prev.onclick();
  assert.equal(+ui.clock.value,Math.floor(n/2)-1);
}
const mismatches=pair=>pair[0].pins.flatMap((v,i)=>v!==pair[1].pins[i]?[i]:[]);
assert.equal(String(mismatches(cases[7])),'69,117');
assert.equal(mismatches(cases[8]).length,0);
assert.notEqual(cases[8][0].frames[45][3],cases[8][1].frames[45][3]);
assert.equal(count,1504);
console.log(count,'paired credit sink clocks');
