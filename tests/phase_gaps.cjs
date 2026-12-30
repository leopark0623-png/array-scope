// Run the shipped controls without a browser and cross-check Python recurrence.
const assert=require('node:assert/strict'), vm=require('node:vm');
const {execFileSync}=require('node:child_process');
const page=require('node:fs').readFileSync('phase-gaps.html','utf8');
const ui=Object.fromEntries([...page.matchAll(/\bid="(\w+)"/g)].map(m=>[m[1],{}]));
ui.data.textContent=page.split('<script id="data" type="application/json">')[1].split('</script>')[0];
for(const id of ['jobs','start'])ui[id].value=page.match(new RegExp('id="'+id+'"[^>]*value="(\\d+)"'))[1];
ui.pattern.value=page.match(/<option value="(\w+)"/)[1];
const {run,gaps}=vm.runInNewContext(page.split('<script>')[1].split('</script>')[0]+'\n;({run,gaps})',
  {document:{getElementById:id=>ui[id]}});
assert.equal(ui.actual.textContent,'+340 clocks');
ui.batch.onclick();
assert.equal(ui.actual.textContent,'-874 clocks');
ui.bug.onclick();
assert.equal(ui.actual.textContent,'-528 clocks');
assert.equal(ui.wrong.textContent,'+16 clocks');
assert.match(ui.detail.textContent,/Wrong winner/);
ui.spread.onclick();
assert.match(ui.witness.textContent,/512 after jobs 12 and 26/);
const want=JSON.parse(execFileSync(process.env.PYTHON||'python3',['-B','-c',`
import sys,json
from examples.phase_gaps import PATTERNS, PERIOD, orbit, duration, phase_only
rows=json.load(sys.stdin)
def pair(p):
    return [duration(p,64),duration(phase_only(p),64)]
print(json.dumps({name:[[pair(orbit(rows,i,c,g)) for i in range(PERIOD)] for c in (1,3)]
                  for name,g in PATTERNS.items()}))
`],{input:ui.data.textContent,encoding:'utf8',maxBuffer:4000000}));
let checks=0;
for(const [name,word] of Object.entries(gaps)){
  for(let i=0;i<2112;i++)for(const [k,c] of [1,3].entries()){
    const r=run(i,word,c);
    assert.deepEqual([r.time[64],r.guess[64]],want[name][k][i]);
    checks++;
  }
  ui.pattern.value=name;ui.pattern.oninput();
  for(const i of [0,1,10,2111]){
    ui.start.value=String(i);ui.start.oninput();
    let idle=0;
    for(let n=1;n<=64;n++){
      if(n>1)idle+=word[(n-2)%word.length];
      ui.jobs.value=String(n);ui.jobs.oninput();
      const v=Array.from(ui.rows.innerHTML.matchAll(/<td>(\d+)<\/td>/g),m=>+m[1]);
      assert.deepEqual([v[1],v[4]],[idle,idle]);
      assert.equal(parseInt(ui.actual.textContent),v[2]-v[5]);
      if(n===1)assert.deepEqual([v[0],v[3]],[i,i]);
      else assert.deepEqual([v[0]%2,v[3]%2],Array(2).fill(word[(n-2)%word.length]%2));
      assert.doesNotMatch(ui.plot.innerHTML,/undefined|NaN|Infinity/);
    }
  }
}
console.log(checks+' policy runs matched Python on both lines, 1280 control settings checked');
