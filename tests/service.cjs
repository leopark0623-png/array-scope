// Verify the paired offline inspector against every stored clock.
const fs = require("node:fs"), vm = require("node:vm");
const assert = require("node:assert/strict");
const html = fs.readFileSync("handshake.html","utf8");
const elements = new Map();
for(const [,id] of html.matchAll(/ id="([a-z0-9]+)"/g))
  elements.set(id,{selectedIndex:0,lastElementChild:{style:{}},
                   getBoundingClientRect(){return {left:0,width:100}}});
const el = id => elements.get(id);
const ctx = vm.createContext({window:{},document:{getElementById:el}});
vm.runInContext(fs.readFileSync("examples/service.js","utf8"),ctx);
vm.runInContext(html.split("<script>")[1].split("</script>")[0],ctx);
const expected = [[13,16],[388,318],[30,30],[19,22]];
let checked = 0;
for(const [i,totals] of expected.entries()){
  el("cases").selectedIndex=i;
  el("cases").onchange();
  const limit=Math.max(...totals);
  assert.equal(el("seek").max,limit-1);
  for(let t=0;t<limit;t++){
    el("seek").oninput({target:{value:String(t)}});
    assert.equal(el("clock").textContent,"CLK "+t);
    for(const n of [0,1]){
      const trace=ctx.window.service[i][n][1];
      assert.equal(trace.length,totals[n]);
      const body=el("info"+n).innerHTML;
      if(t>=trace.length){ assert.ok(body.includes("Complete at"));continue; }
      const [phase,tile,step,panel,target,offset,data,ready,early,fill]=trace[t];
      assert.ok(body.includes("<dd>"+fill+" / "));
      if(panel==="-"){
        assert.ok(body.includes(phase==="reset"?">Reset<":">Idle<"));
      }else{
        assert.ok(body.includes(ready?">Accepted<":">Blocked<"));
        assert.ok(body.includes("T"+target+" / "+panel+(early?" (early)":"")));
        assert.ok(body.includes("<dd>"+data.match(/../g).join(" ")+"</dd>"));
        assert.ok(body.includes("Byte offset</dt><dd>"+offset+"<"));
      }
    }
    checked++;
  }
  el("next").onclick();
  assert.equal(el("seek").value,limit-1);
  el("band0").onclick({clientX:0});
  el("prev").onclick();
  assert.equal(el("seek").value,0);
  el("jump").onclick();
  assert.equal(el("seek").value,[2,32,8,2][i]);
}
console.log("Checked",checked,"paired port positions across",expected.length,"experiments");
