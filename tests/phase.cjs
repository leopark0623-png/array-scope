const fs=require("node:fs"), vm=require("node:vm"), assert=require("node:assert/strict");
const html=fs.readFileSync("phase.html","utf8"), controls=new Map();
for (const [,name] of html.matchAll(/ id="([a-z]+)"/g))
  controls.set(name,{addEventListener(type,fn){this[type]=fn;}});
const el=name=>controls.get(name);
const ctx=vm.createContext({document:{getElementById:el}});
vm.runInContext(fs.readFileSync("examples/phase.js","utf8"),ctx);
vm.runInContext(html.split("<script>")[1].split("</script>")[0],ctx);
const runs=vm.runInContext("traces",ctx);
assert.equal(runs.length,4);
for(const [i,r] of runs.entries()){
  assert.equal(r.start,i<2?48:49);
  assert.equal(r.cycles,[100,101,103,102][i]);
  assert.equal(r.reads,26);
  assert.equal(r.cycles,r.start+r.ticks.length);
  assert.equal(r.path.slice(4).join(),i%2?'2,1':'1,2');
}
const cursor=el('cursor'), lanes=el('lanes');
assert.equal(cursor.max,53);
for(let j=0;j<=53;j++){
  cursor.value=String(j);
  cursor.oninput();
  assert.equal(el('offset').textContent,'Offset +'+j);
  const view=lanes.innerHTML;
  assert.equal((view.match(/ now"/g)||[]).length,4);
  assert.equal((view.match(/Complete/g)||[]).length,runs.filter(r=>j>=r.ticks.length).length);
  assert.match(view,/100 · winner/);
  assert.match(view,/102 · winner/);
}
el('next').onclick();
assert.equal(cursor.value,53);
el('first').onclick();
assert.match(lanes.innerHTML,/t=53 · tile 0 · drain/);
el('second').onclick();
assert.match(lanes.innerHTML,/t=71 · tile 2 · drain/);
lanes.click({clientX:15,target:{closest:()=>({getBoundingClientRect:()=>({left:15,width:220})})}});
el('prev').onclick();
assert.equal(cursor.value,0);
console.log("Phase replay verified across 54 offsets and both drain events");
