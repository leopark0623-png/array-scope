const fs=require("node:fs"),vm=require("node:vm"),assert=require("node:assert/strict");
const html=fs.readFileSync("uncertainty.html","utf8"),map=new Map();
for(const [,id] of html.matchAll(/ id="([a-z]+)"/g))
  map.set(id,{setAttribute(k,v){this[k]=v;},querySelector(){return {focus(){}};}});
const get=id=>map.get(id);
get('budget').value=309;
get('stage').value=0;
const ctx=vm.createContext({document:{getElementById:get}});
vm.runInContext(fs.readFileSync("examples/uncertainty.js","utf8"),ctx);
vm.runInContext(html.split("<script>")[1].split("</script>")[0],ctx);
const csv=fs.readFileSync("examples/uncertainty.csv","utf8").trim().split("\n").slice(1);
assert.equal(csv.length,80);
for(const [stage,min,count] of [[0,307,0],[6,304,0],[12,294,540],[18,294,720]]){
  get('stage').value=String(stage);
  get('stage').onchange();
  let last=0;
  for(let d=293;d<=322;d++){
    get("budget").value=String(d);
    get("budget").oninput();
    const feasible=parseInt(get("count").textContent);
    assert.ok(feasible>=last);
    last=feasible;
    assert.equal(feasible>0,d>=min);
    if(d===300)assert.equal(feasible,count);
    if(d===322)assert.equal(feasible,720);
    if(!stage && d>=306 && d<=309)assert.equal(feasible,[0,12,24,102][d-306]);
    if(stage>=12 && feasible)assert.equal(Number(get("gap").textContent),0);
    for(const row of csv){
      const [space,offset,r,w,best,,nom,deadline,robust]=row.split(',');
      if(Number(space)!==stage)continue;
      get('chart').onclick({target:{closest:()=>({dataset:{offset}})}});
      const selected=!feasible?'No feasible order':'Selected '+(stage===0 && d<309?deadline:robust);
      assert.equal(get('readout').textContent,
        'Offset '+offset+'  ·  Best '+best+'  ·  Nominal '+nom+'  ·  '+selected+'  |  Read '+r+'  Write '+w);
      assert.equal((get('chart').innerHTML.match(/aria-pressed="true"/g)||[]).length,1);
    }
  }
}
for(const id of ['target','low','tight','wide','all']){
  get(id).onclick();
  assert.equal(get(id)['aria-pressed'],'true');
}
console.log('Deadline lab verified across 4 buffers, 30 deadlines and 20 offsets');
