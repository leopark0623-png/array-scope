const fs=require("node:fs"),vm=require("node:vm"),assert=require("node:assert/strict");
const html=fs.readFileSync("divergence.html","utf8"),map=new Map();
for(const [,id] of html.matchAll(/ id="([a-z]+)"/g)){
  map.set(id,{style:{},selectedIndex:0});
}
const get=id=>map.get(id);
const ctx=vm.createContext({window:{location:{hash:"#retry"}},document:{getElementById:get}});
vm.runInContext(fs.readFileSync("examples/faults.js","utf8"),ctx);
vm.runInContext(fs.readFileSync("examples/retry-pins.js","utf8"),ctx);
const rail=get("rail");
rail.children=Array.from({length:65},()=>({classList:{add(){},remove(){}}}));
vm.runInContext(html.split("<script>")[1].split("</script>")[0],ctx);
assert.equal(get("seek").value,50);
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
let clocks=0,live=0;
for(const [i,capture] of ctx.window.retryPins.entries()){
  get("pick").selectedIndex=i+4;
  get("pick").onchange();
  assert.equal(get("seek").value,50);
  assert.match(get("bus").textContent,/Bus clock 368 .*Generation 2 .*Tile 2/);
  assert.match(get("top").textContent,/B\[0,0\] = 83 .*offered 332 .*accepted 365/);
  assert.match(get("left").textContent,/A\[2,0\] = 73 .*accepted 329/);
  assert.equal(get("status").textContent,(1-i)+" / 4 differ");
  assert.match(get("rows").innerHTML,i?/>6059<\/td><td>6059</:/>6059<\/td><td>6060</);
  get("next").onclick();
  assert.equal(get("status").textContent,"0 / 4 differ");
  for(const [t,[,control,,truth]] of capture.frames.entries()){
    get("seek").oninput({target:{value:String(t)}});
    assert.equal(get("origin").hidden,false);
    const clock=capture.stream.absolute[t];
    assert.ok(get("bus").textContent.startsWith(control==="R"?"Local clear":"Bus clock "+clock+" "));
    clocks++;
    for(const [p,values] of truth.entries()){
      get("grid").onclick({target:{closest:()=>({dataset:{id:String(p)}})}});
      if(values[0]){
        for(const [id,idx] of [["left",1],["top",3]]){
          const item=get(id).textContent;
          assert.ok(item.includes(" = "+values[idx]+" ·"));
          assert.ok(+item.match(/accepted (\d+)/)[1]<clock);
          assert.equal(item.endsWith("held"),control==="0");
        }
        live++;
      }else assert.equal(get("top").textContent,"");
    }
  }
}
get("pick").selectedIndex=0;
get("pick").onchange();
assert.equal(get("origin").hidden,true);
assert.equal(clocks,130);
console.log("Verified",clocks,"retry replay clocks and",live,"live operand pairs");
