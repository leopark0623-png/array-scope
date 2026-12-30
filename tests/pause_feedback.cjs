// Replay the actual shipped page and compare its feedback rows with C++.
const assert=require('node:assert/strict'),vm=require('node:vm');
const {execFileSync}=require('node:child_process');
const page=require('node:fs').readFileSync('phase-gaps.html','utf8');
const ui=Object.fromEntries([...page.matchAll(/\bid="(\w+)"/g)].map(m=>[m[1],{}]));
ui.data.textContent=page.split('<script id="data" type="application/json">')[1].split('</script>')[0];
for(const [tag] of page.matchAll(/<input [^>]+>/g)){
  ui[tag.match(/id="(\w+)"/)[1]].value=tag.match(/value="(-?\d+)"/)[1];
}
for(const [,id,v] of page.matchAll(/<select id="(\w+)"><option value="(\w+)"/g))ui[id].value=v;
const ctx=vm.createContext({document:{getElementById:id=>ui[id]}});
for(const tag of ['<script>','<script id="planner">','<script id="observer">'])
  vm.runInContext(page.split(tag)[1].split('</script>')[0],ctx);
const rows=JSON.parse(ui.data.textContent);
const cases=[];
function check(){
  const p=+ui.source.value,c=+ui.setup.value,e=+ui.offset.value;
  const numbers=Array.from(ui.costs.innerHTML.matchAll(/<td>([\d, ]+)<\/td>/g),m=>m[1]);
  assert.equal(numbers.length,9);
  assert.match(ui.bin.textContent,new RegExp('reported '+(rows[p][c]+e)+' '));
  assert.doesNotMatch(ui.bars.innerHTML,/NaN|undefined|Infinity/);
  cases.push([p,c,e,numbers]);
  return [+numbers[2],+numbers[5],+numbers[8]];
}
assert.deepEqual(check(),[1248,1512,1148]);
ui.offset.value=1;ui.offset.oninput();assert.deepEqual(check(),[1248,720,720]);
ui.limit.onclick();assert.deepEqual(check(),[996,1234,1234]);
ui.loss.onclick();assert.deepEqual(check(),[210,1206,1206]);
ui.cross.onclick();assert.deepEqual(check(),[1248,1512,1148]);
const covered=new Set();
for(const col of [1,3]){
  ui.setup.value=col;ui.setup.oninput();
  for(let p=0;p<2112;p++){
    const key=col+'/'+(rows[p][col]>>3);
    if(covered.has(key))continue;
    covered.add(key);
    ui.source.value=p;ui.source.oninput();
    for(let e=-2;e<=2;e++){
      ui.offset.value=e;ui.offset.oninput();check();
    }
  }
}
const output=execFileSync(process.env.PYTHON||'python3',['-B','-c',`
from examples.pause_feedback import *
import json
rows=table()
cases=json.load(sys.stdin)
suffix=ideal(rows)
plans=iter(controller([(b,rows[p][c]+e) for p,c,e,_ in cases for b in (0,2)]))
for p,c,e,shown in cases:
    first=rows[p][c]
    expected=[]
    for plan in (FIXED,next(plans),next(plans)):
        t=first
        for j in range(1,64):
            if j in plan:t+=2
            t+=rows[(p+t)%PERIOD][1]
        expected.extend([', '.join(map(str,plan)),str(t),str(t-first-suffix[(p+first)%PERIOD])])
    if expected!=shown:raise AssertionError((p,c,e,expected,shown))
print(len(cases),'feedback panel states matched C++ pause masks and Python costs')
`],{input:JSON.stringify(cases),encoding:'utf8'});
console.log(output.trim());
