const fs=require("node:fs"),vm=require("node:vm"),assert=require("node:assert/strict");
const html=fs.readFileSync("divergence.html","utf8"),map=new Map();
for(const [,id] of html.matchAll(/ id="([a-z]+)"/g)){
  map.set(id,{style:{},selectedIndex:0});
}
const get=id=>map.get(id);
const ctx=vm.createContext({window:{},document:{getElementById:get}});
vm.runInContext(fs.readFileSync("examples/faults.js","utf8"),ctx);
const rail=get("rail");
rail.children=Array.from({length:14},()=>({classList:{add(){},remove(){}}}));
vm.runInContext(html.split("<script>")[1].split("</script>")[0],ctx);
let checks=0;
for(const [i,x] of ctx.window.captures.entries()){
  get("pick").selectedIndex=i;
  get("pick").onchange();
  assert.equal(get("seek").value,[2,3,10,0][i]);
  for(const [t,[,, ,truth,diff]] of x.frames.entries()){
    get("seek").oninput({target:{value:String(t)}});
    assert.equal(rail.selected,t);
    for(const [p,expected] of truth.entries()){
      get("grid").onclick({target:{closest:()=>({dataset:{id:String(p)}})}});
      const values=[...get("rows").innerHTML.matchAll(/<td>(-?\d+)<\/td>/g)].map(m=>+m[1]);
      assert.deepEqual(values,Array.from(expected,(v,k)=>[v,(diff[p]||expected)[k]]).flat());
      assert.equal(get("loc").textContent,"PE ("+Math.floor(p/3)+","+p%3+")");
      checks++;
    }
  }
  get("next").onclick();
  assert.equal(get("seek").value,13);
  get("first").onclick();
  assert.equal(get("seek").value,[2,3,10,0][i]);
}
assert.equal(checks,504);
console.log("Verified",checks,"cell selections across four captures");
