const assert = require('node:assert/strict');
const fs = require('node:fs');
const cp = require('node:child_process');
const vm = require('node:vm');
const page = fs.readFileSync('series.html','utf8');
const ui = {};
for(const [,id] of page.matchAll(/ id="(\w+)"/g))
  ui[id]={style:{},setAttribute(k,v){this[k]=v}};
ui.captures.textContent=page.split('id="captures">')[1].split('</script>')[0];
const data=JSON.parse(ui.captures.textContent);
vm.runInNewContext(page.split('<script>')[1].split('</script>')[0],
                   {document:{getElementById:id=>ui[id]}});
const csv=fs.readFileSync('examples/series.csv','utf8').trim().split('\n').slice(1);
assert.equal(csv.length,252);
for(const line of csv){
  const [delay,tags,bytes,peak,wait,c,q,tail]=line.split(',').map(Number);
  ui.delay.oninput({target:{value:String(delay)}});
  assert.equal(ui['v'+tags].textContent,c+' / '+q);
  assert.deepEqual(data.sweep[delay-2][tags-1],[c,q,wait,peak]);
  assert.equal(bytes,4*tags);
  assert.equal(tail,q-c);
}
let count=0;
const codes={load:'L',stall:'S',reset:'R',mac:'M',commit:'K',store:'W'};
const input=fs.readFileSync('examples/series.txt','utf8');
for(const delay of [9,32,64]){
  ui['d'+delay].onclick();
  const lat=Array(64).fill(1);
  lat[2]=delay;lat[3]=delay-1;lat[7]=64;lat[8]=63;
  for(let tags=1;tags<=4;tags++){
    ui['t'+tags].onclick();
    const flags='--resume 1 --replace 1 --order snake --size 1 --banks 4 --bandwidth 4 '+
      '--copy-width 1 --recycle 1 --stage 0 --response elastic --split-words 1 '+
      '--return-path tagged --credits 2 --trace 1 --response-ready 1111111111100011 '+
      '--reset-list 4,9 --tags '+tags+' --latency '+lat.join(',');
    const ref=JSON.parse(cp.execFileSync('build/arrayscope',flags.split(' '),{input,encoding:'utf8'}));
    const run=data.cases[delay][tags-1];
    assert.deepEqual(ref.c,[[-32512,-510]]);
    assert.deepEqual(ref.return_path.tail_drops,run.tail);
    assert.equal(run.phases.length,ref.trace.length);
    const active=new Set();
    for(let t=0;t<=ref.return_path.quiet_cycle;t++){
      ui.tick.oninput({target:{value:String(t)}});
      count++;
      const e=ref.trace[t];
      if(e){
        assert.equal(run.phases[t],codes[e.phase]);
        const reply=e.stale||e.response;
        if(reply||e.grants||e.collect!=null)
          assert.deepEqual(run.events[t],[e.grants?e.generation:null,reply?.issued??null,
                           +!!reply?.ready,+!!e.stale,e.collect??null]);
        else assert.equal(run.events[t],undefined);
        if(e.stale?.ready)active.delete(e.stale.issued);
        if(e.collect!=null)active.delete(e.collect);
        if(e.grants)active.add(t);
      }else{
        const drop=run.tail.find(([,when])=>when===t);
        if(drop)active.delete(drop[0]);
        assert.equal(ui.port.textContent,drop?'Drop #'+drop[0]:'No discard');
      }
      assert.deepEqual(Array.from(ui.slots.textContent.matchAll(/#(\d+)/g),v=>+v[1]),[...active]);
    }
    ui.commit.onclick();
    assert.match(ui.note.textContent,/visible/);
    ui.quiet.onclick();
    assert.equal(ui.slots.textContent,'No occupied slots');
    assert.match(ui.note.textContent,/quiet/);
  }
}
console.log('Checked 252 configurations and 12 timelines across '+count+' clocks including drain');
