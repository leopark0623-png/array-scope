const fs=require('node:fs'),vm=require('node:vm'),assert=require('node:assert/strict');
const html=fs.readFileSync('blind.html','utf8'),ui={};
for(const [,id] of html.matchAll(/ id="([a-z]+)"/g))ui[id]={};
ui.deadline.value=467;
ui.tick.value=0;
const buttons=Array.from({length:24},()=>({focus(){}}));
ui.matrix.querySelectorAll=()=>buttons;
const context=vm.createContext({document:{getElementById:id=>ui[id]}});
vm.runInContext(fs.readFileSync('examples/blind.js','utf8'),context);
vm.runInContext(html.split('<script>')[1].split('</script>')[0],context);
const rows=vm.runInContext('comparison',context);
assert.equal(ui.result.textContent,'Offset 4 · 473 → 467 clocks');
assert.equal(ui.phases.textContent,'Load / Wait');
assert.ok(ui.verdict.textContent.endsWith('Paced, Phase known.'));
let frames=0;
for(let limit=462;limit<=473;limit++){
  ui.deadline.value=limit;
  ui.deadline.oninput();
  assert.equal((ui.matrix.innerHTML.match(/class="pass"/g)||[]).length,
    rows.reduce((n,r)=>n+r.runs.filter(t=>t.cycles<=limit).length+Number(r.runs.every(t=>t.cycles<=limit)),0));
}
for(const [k,b] of buttons.entries()){
  b.onclick();
  assert.equal((ui.matrix.innerHTML.match(/aria-pressed="true"/g)||[]).length,4);
  assert.equal(ui.heading.textContent,'Retry at offset '+k%6);
}
for(let i=0;i<6;i++){
  buttons[i].onclick();
  const a=rows[0].runs[i],b=rows[2].runs[i];
  assert.equal(a.reset,b.reset);
  assert.equal(a.stages.length,a.cycles-a.reset-1);
  assert.equal(b.stages.length,b.cycles-b.reset-1);
  for(let t=0;t<a.stages.length;t++){
    ui.tick.value=t;
    ui.tick.oninput();
    assert.equal(ui.clock.textContent,'Clock '+(a.reset+t+1));
    assert.equal(ui.phases.textContent.endsWith('Done'),t>=b.stages.length);
    frames++;
  }
  ui.a.getBoundingClientRect=()=>({left:0,width:400});
  ui.a.onclick({clientX:400});
  assert.equal(ui.tick.value,a.stages.length-1);
}
console.log('Checked',frames,'retry frames, 24 cells and 12 deadlines');
