const fs=require("node:fs"),vm=require("node:vm"),assert=require("node:assert/strict");
const html=fs.readFileSync("recovery.html","utf8"),map=new Map();
for(const [,id] of html.matchAll(/ id="([a-z]+)"/g))
  map.set(id,{setAttribute(k,v){this[k]=v;}});
const get=id=>map.get(id);
const ctx=vm.createContext({window:{},document:{getElementById:get}});
vm.runInContext(fs.readFileSync("examples/recovery.js","utf8"),ctx);
vm.runInContext(html.split("<script>")[1].split("</script>")[0],ctx);
const csv=fs.readFileSync("examples/recovery.csv","utf8").trim().split("\n").slice(1);
assert.equal(ctx.window.recovery.length,101);
for(let t=0;t<=100;t++){
  const row=ctx.window.recovery[t];
  assert.equal(row.join(","),csv[t]);
  get("cut").oninput({target:{value:String(t)}});
  assert.equal(get("label").textContent,"Clock "+t);
  assert.equal(get("loss").textContent,row[2]+" B");
  assert.equal(get("result").textContent,(t===100?"A":"B")+" at "+row[4]);
  assert.equal(get("delay").textContent,t===100?"No reset":row[7]+" clocks");
  assert.equal((get("chart").innerHTML.match(/data-pick="yes"/g)||[]).length,1);
}
get("next").onclick();
assert.equal(get("cut").value,100);
get("prev").onclick();
assert.equal(get("race")["aria-pressed"],"true");
get("partial").onclick();
assert.equal(get("loss").textContent,"31 B");
get("chart").getBoundingClientRect=()=>({width:101,left:0});
get("chart").onclick({clientX:0});
get("prev").onclick();
assert.equal(get("cut").value,0);
console.log("Verified 101 reset positions");
