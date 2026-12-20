const fs=require("node:fs"),vm=require("node:vm"),assert=require("node:assert/strict");
const html=fs.readFileSync("reduction.html","utf8"),nodes=new Map();
for(const [,id] of html.matchAll(/ id="([a-z]+)"/g))
  nodes.set(id,{style:{},children:Array.from({length:22},()=>({setAttribute(k,v){this[k]=v}}))});
const elem=id=>nodes.get(id);
const ctx=vm.createContext({document:{getElementById:elem}});
vm.runInContext(fs.readFileSync("examples/reduction.js","utf8"),ctx);
vm.runInContext(html.split("<script>")[1].split("</script>")[0],ctx);
assert.equal((elem("picks").innerHTML.match(/<button/g)||[]).length,22);
for(let i=0;i<=21;i++){
  elem("picks").onclick({target:{closest:()=>({dataset:{i}})}});
  assert.equal(elem("picks").children[i]["aria-pressed"],"true");
  assert.equal(elem("result").className==="bad",i===3);
  const bar=elem("track").innerHTML;
  assert.equal(bar.includes('class="fault">13'),i===3);
  assert.equal(bar.includes('class="wait"'),i>0);
  assert.equal(bar.split("<span").length-1,i?23:22);
  assert.equal(elem("detail").innerHTML.includes("-7 at 13"),i===3);
}
elem('clear').onclick();
assert.equal(elem("label").textContent,"None · 22 clocks");
elem('jump').onclick();
assert.equal(elem("label").textContent,"R3 · 23 clocks");
console.log("Checked 22 wait placements and two shortcuts");
