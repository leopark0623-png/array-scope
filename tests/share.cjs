'use strict';
const assert=require('node:assert/strict'),fs=require('node:fs'),vm=require('node:vm');
const html=fs.readFileSync(__dirname+'/../share.html','utf8');
const ui={};
for(const [,id] of html.matchAll(/ id="(\w+)"/g))ui[id]={};
ui.preset.value='greedy_worst';
ui.data.textContent=html.match(/id="data">(.+?)<\/script>/)[1];
const ctx={document:{getElementById:id=>ui[id]}};
vm.runInNewContext(html.match(/<script>([\s\S]*?)<\/script>/)[1],ctx);
const data=JSON.parse(ui.data.textContent);
let clocks=0;
assert.equal(Object.keys(data).length,4);
for(const [key,group] of Object.entries(data)){
  ui.preset.value=key;
  ui.preset.onchange();
  const t=key==='greedy_worst'?13:10;
  assert.equal(ui.clock.textContent,'Clock '+t);
  assert.equal(ui.commands.textContent,group.map(r=>r.input).join('\n'));
  assert.ok(ui.config.textContent.includes('stall cap '+group[1].input.split(' ')[12]));
  assert.equal(group.length,4);
  const n=Math.max(...group.map(r=>r.rows.length));
  assert.equal(ui.slider.max,n-1);
  for(let i=0;i<n;i++){
    ui.slider.oninput({target:{value:String(i)}});
    const events=Array.from(ui.details.innerHTML.matchAll(/<code>([\s\S]*?)<\/code>/g),m=>m[1]);
    const cells=Array.from(ui.tracks.innerHTML.matchAll(/<button class="([^"]*)" data-t="(\d+)"[^>]*>(.*?)<\/button>/g));
    assert.equal(cells.length,4*n);
    for(const [j,run] of group.entries()){
      const row=run.rows[i], [,style,k,glyph]=cells[j*n+i];
      assert.ok(style.includes('sel'));
      assert.equal(+k,i);
      assert.equal(style.includes('tail'),i>=run.publish && i<run.drain);
      assert.equal(events[j],!row?'Drained':row[0]==='reset'?'Reset':row[1].join('\n')||'Idle');
      const action=row?.[1][0]?.split(' ')[0];
      assert.equal(glyph,!row?'':row[0]==='reset'?'R':
        ({take:'T',drop:'D',discard:'C',hold:'H',old:'H','hold-copy':'H'})[action]||'·');
      clocks++;
    }
  }
  ui.next.onclick();
  assert.equal(ui.slider.value,n-1);
  ui.tracks.onclick({target:{dataset:{t:'0'}}});
  ui.prev.onclick();
  assert.equal(ui.slider.value,0);
  ui.next.onclick();
  assert.equal(ui.slider.value,1);
  ui.jump.onclick();
  assert.equal(ui.slider.value,t);
}
console.log('Matched '+clocks+' lane positions across four paired replays');
