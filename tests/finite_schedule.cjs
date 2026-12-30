// Execute both page scripts and send exported traces back through Python.
const assert=require('node:assert/strict'),vm=require('node:vm');
const {execFileSync}=require('node:child_process');
const page=require('node:fs').readFileSync('phase-gaps.html','utf8');
const ui=Object.fromEntries([...page.matchAll(/\bid="(\w+)"/g)].map(m=>[m[1],{}]));
ui.data.textContent=page.split('<script id="data" type="application/json">')[1].split('</script>')[0];
for(const [tag] of page.matchAll(/<input [^>]+>/g)){
  const id=tag.match(/id="(\w+)"/)[1];
  for(const k of ['min','max','value'])ui[id][k]=Number(tag.match(new RegExp(k+'="(-?\\d+)"'))[1]);
}
ui.pattern.value='spread';
const context=vm.createContext({document:{getElementById:id=>ui[id]}});
for(const begin of ['<script>', '<script id="planner">'])
  vm.runInContext(page.split(begin)[1].split('</script>')[0],context);
const captures=[],visible=[];
function sample(){
  const trace=JSON.parse(ui.capture.textContent);
  const numbers=Array.from(ui.plans.innerHTML.matchAll(/<td>(\d+)<\/td>/g),m=>+m[1]);
  assert.equal(trace.gaps.length,63);
  assert.equal(trace.gaps.filter(v=>v===2).length,3);
  assert.equal(numbers.length,6);
  for(const k of ['one','two','three'])assert.ok(ui[k].min<=ui[k].value&&ui[k].value<=ui[k].max);
  assert.equal((ui.strip.innerHTML.match(/#a54317/g)||[]).length,3);
  captures.push(trace);visible.push(numbers);
  return numbers;
}
assert.deepEqual(sample(),[58496,57358,1138,58156,57448,708]);
ui.robust.onclick();
assert.deepEqual(sample(),[58156,57358,798,58520,57448,1072]);
assert.match(ui.impact.textContent,/warm \+340, delayed -364/);
ui.worst.onclick();
assert.equal(sample()[2],1854);
for(const phase of [0,1,10,868,1190,1192,2111]){
  ui.origin.value=phase;ui.origin.oninput();
  ui.uniform.onclick();sample();
  ui.robust.onclick();sample();
  ui.useWarm.onclick();assert.equal(sample()[2],0);
  ui.useDelay.onclick();assert.equal(sample()[5],0);
  for(const id of ['one','two','three']){
    ui[id].value=ui[id].min;ui[id].oninput();sample();
    ui[id].value=ui[id].max;ui[id].oninput();sample();
  }
}
const expected=JSON.parse(execFileSync(process.env.PYTHON||'python3',['-B','-c',`
from examples.finite_schedule import *
rows=table()
results=[]
for item in json.load(sys.stdin):
    obj=capture(json.dumps(item))
    values=[]
    for d in (False,True):
        t=replay(rows,**obj,delayed=d)[-1]+1-obj['start']
        opt=best(rows,obj['start'],64,d,3,2)
        values.extend([t,opt.clocks,t-opt.clocks])
    results.append(values)
print(json.dumps(results))
`],{input:JSON.stringify(captures),encoding:'utf8'}));
assert.deepEqual(visible,expected);
console.log(captures.length+' exported schedules and both policy totals matched Python');
