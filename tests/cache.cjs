const fs=require("node:fs"),vm=require("node:vm"),assert=require("node:assert/strict");
const html=fs.readFileSync("cache.html","utf8"),nodes=new Map();
for(const [,id] of html.matchAll(/ id="([a-z]+)"/g))
  nodes.set(id,{setAttribute(k,v){this[k]=v},children:Array.from({length:8},()=>({focus(){}}))});
const elem=id=>nodes.get(id);
const ctx=vm.createContext({document:{getElementById:elem},assert});
vm.runInContext(fs.readFileSync("examples/cache.js","utf8"),ctx);
vm.runInContext(html.split("<script>")[1].split("</script>")[0],ctx);
for(const mode of [0,1]){
  elem(mode?"one":"zero").onclick();
  for(const [i,t] of [4,5,10,11,16,17,22,23].entries()){
    elem("track").onclick({target:{closest:()=>({dataset:{i}})}});
    assert.ok(elem("location").textContent.startsWith("Clock "+t+" "));
    assert.equal(elem("status").textContent,t===16?(mode?"Mismatch in east and sum":"Mismatch in east"):
      t===17&&mode?"Mismatch in sum":"Registers agree");
    assert.equal(elem("fault").innerHTML.includes("Wrong product"),!!mode);
    assert.ok(elem("clean").innerHTML.includes("Matches product"));
  }
  elem("jump").onclick();
  assert.ok(elem("location").textContent.includes("Clock 16"));
  assert.ok(elem("fault").innerHTML.includes("<b>-7</b>"));
  assert.ok(elem("clean").innerHTML.includes("<b>9</b>"));
}
console.log("Resident cache replay checked all 16 compute selections");
