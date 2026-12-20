// Replay the offline timing page at every clock with a minimal DOM adapter.
const assert = require("node:assert/strict");
const fs = require("node:fs");
const vm = require("node:vm");
const html = fs.readFileSync("overlap.html","utf8");
const ids = new Map();
for(const [,id] of html.matchAll(/ id="([a-z]+)"/g)){
  ids.set(id,{selectedIndex:0,style:{setProperty(){}},firstElementChild:{style:{}}});
}
const el=id=>ids.get(id);
for(let i=0;i<2;i++) ids.set("status"+i,{});
const context = vm.createContext({window:{},document:{getElementById:el}});
vm.runInContext(fs.readFileSync("examples/bus.js","utf8"),context);
vm.runInContext(html.split("<script>")[1].split("</script>")[0],context);
const cases=context.window.BUS_CASES;
const totals=[[160,140],[160,160],[388,388],[406,326],[115,98],[25,25]];
assert.equal(cases.length,totals.length);
let ticks=0;
for(const [i,d] of cases.entries()){
  el("cases").selectedIndex=i;
  el("cases").onchange();
  const [n,m]=totals[i];
  assert.equal(el("headline").textContent,n+" → "+m+" clocks");
  assert.equal(el("seek").max,n-1);
  let peak=0;
  for(let t=0;t<n;t++){
    el("seek").value=t;
    el("seek").oninput();
    assert.equal(el("prev").disabled,t===0);
    assert.equal(el("next").disabled,t===n-1);
    assert.equal(el("status1").textContent==="Complete",t>=m);
    const occupancy=Number(el("fill").textContent.split(" ")[1]);
    assert(occupancy>=0 && occupancy<=d.stage);
    peak=Math.max(peak,occupancy);
    ticks++;
  }
  assert.equal(peak,d.pair[1].peak);
}
console.log("Checked",ticks,"paired timeline positions across",cases.length,"experiments");
