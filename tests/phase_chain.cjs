// Check the shipped JS against independent vector doubling in Python.
const assert=require('node:assert/strict'), vm=require('node:vm');
const {execFileSync}=require('node:child_process');
const page=require('node:fs').readFileSync('phase-chain.html','utf8');
const ui=Object.fromEntries([...page.matchAll(/\bid="(\w+)"/g)].map(m=>[m[1],{}]));
ui.data.textContent=page.split('<script id="data" type="application/json">')[1].split('</script>')[0];
const data=JSON.parse(ui.data.textContent);
for(const [id,v] of Object.entries({state:'moving',start:0,pair:0,jobs:64}))ui[id].value=String(v);
const path=vm.runInNewContext(page.split('<script>')[1].split('</script>')[0]+'\n;path',
  {document:{getElementById:id=>ui[id]}});
assert.match(ui.gain.textContent,/832 clocks slower/);
ui.jobs.value='7';ui.jobs.oninput();
assert.match(ui.gain.textContent,/18 clocks slower/);
ui.six.onclick();assert.match(ui.gain.textContent,/930 clocks faster/);
ui.later.onclick();assert.match(ui.gain.textContent,/990 clocks slower/);
ui.zero.onclick();assert.match(ui.note.textContent,/40 clocks faster/);
const want=JSON.parse(execFileSync(process.env.PYTHON||'python3',['-B','-c',`
import sys,json
from examples.phase_chain import doubling
print(json.dumps({name:[[doubling(rows,c,n) for n in (1,64,1000000)] for c in range(5)]
                  for name,rows in json.load(sys.stdin).items()}))
`],{input:ui.data.textContent,encoding:'utf8'}));
let checks=0;
for(const state of ['fixed','moving']){
  const rows=data[state];
  for(let i=0;i<rows.length;i++)for(let c=0;c<5;c++){
    const p=path(rows,2*i,c);
    assert.equal(p.span%2112,0);
    [1,64,1000000].forEach((n,j)=>{
      assert.equal(p.elapsed(n),want[state][c][j][i]);checks++;
    });
  }
  ui.state.value=state;ui.state.oninput();
  for(const [k,[a,b]] of [[1,3],[2,3],[0,4],[0,1]].entries()){
    ui.pair.value=String(k);ui.pair.oninput();
    for(const start of [0,6,28,2110]){
      ui.start.value=String(start);ui.start.oninput();
      const clocks=[0,0];
      for(let n=1;n<=64;n++){
        for(const [i,c] of [a,b].entries()){
          const phase=(start+clocks[i])%2112;
          const column=n===1?c:([0,2].includes(c)?0:1);
          clocks[i]+=rows[phase/2][column];
        }
        ui.jobs.value=String(n);ui.jobs.oninput();
        const values=Array.from(ui.rows.innerHTML.matchAll(/<td>(\d+)<\/td>/g),m=>+m[1]);
        assert.deepEqual([values[0],values[3]],clocks);
        assert.deepEqual([values[2],values[5]],clocks.map(t=>(start+t)%2112));
        assert.doesNotMatch(ui.plot.innerHTML,/undefined|NaN|Infinity/);
      }
    }
  }
}
console.log(checks+' JS durations matched Python doubling and 2048 control settings matched direct sums');
