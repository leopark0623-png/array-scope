const fs=require("node:fs"),vm=require("node:vm"),assert=require("node:assert/strict");
const html=fs.readFileSync("boundary.html","utf8"),map=new Map();
for(const [,id] of html.matchAll(/ id="([a-z]+)"/g)){
  const parts={strong:{},span:{}};
  map.set(id,{querySelector:key=>parts[key]});
}
const get=id=>map.get(id);
const ctx=vm.createContext({window:{},document:{getElementById:get}});
vm.runInContext(fs.readFileSync("examples/tap.js","utf8"),ctx);
get("mode").value="both";
get("factor").value=get("level").value="0";
vm.runInContext(html.split("<script>")[1].split("</script>")[0],ctx);
let n=0;
for(const [i,mode] of ["clean","prefetch","latch","both"].entries()){
  for(const factor of [0,1])for(const level of [0,1,2]){
    get("mode").value=mode;
    get("factor").value=String(factor);
    get("level").value=String(level);
    get(["mode","factor","level"][n%3]).onchange();
    const input=i&1?-7:9,link=i===1||i===2?-7:9;
    const count=level===2?1:factor||level?2:4;
    assert.equal(get("match").textContent,count+" of 4 match");
    assert.equal(get("west").querySelector("strong").textContent,level===2?String(input):"—");
    assert.equal(get("east").querySelector("strong").textContent,level?String(link):"—");
    assert.equal(get("result").querySelector("strong").textContent,String(link*factor-15));
    const classes=Array.from(get("rows").innerHTML.matchAll(/<tr class="([^"]+)"/g),m=>m[1]);
    assert.equal(classes.length,4);
    for(const [j,c] of classes.entries()){
      assert.equal(c.includes("selected"),i===j);
      assert.equal(c.includes("possible"),i===j||count===4||(count===2&&j===3-i));
    }
    n++;
  }
}
console.log("Verified",n,"observation, multiplier and fault combinations");
