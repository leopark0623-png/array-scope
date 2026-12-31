// Exercise the offline script with a minimal DOM. No browser layout check.
const assert=require('node:assert/strict'),fs=require('node:fs'),vm=require('node:vm');
const html=fs.readFileSync('timestamp-margin.html','utf8');
const nodes=Object.fromEntries([...html.matchAll(/ id="(\w+)"/g)].map(m=>[m[1],{style:{},dataset:{}}]));
nodes.data.textContent=html.split('id="data">')[1].split('</script>')[0];
nodes.batch.value=0;nodes.x.value=-2;nodes.y.value=2;nodes.wrap.checked=true;
const ctx=vm.createContext({document:{getElementById:id=>nodes[id]}});
vm.runInContext(html.split('<script>')[1].split('</script>')[0],ctx);
assert.deepEqual([...ctx.draw()],[26840,1146,29572,770]);
const data=JSON.parse(nodes.data.textContent);
let count=0;
for(const [i,[,,,t3,t6,end,,,base,hit]] of data.entries()){
  nodes.batch.value=i;
  for(let x=-3;x<=3;x++)for(let y=-3;y<=3;y++)for(const wrap of [true,false]){
    nodes.wrap.checked=wrap;nodes.x.value=x;nodes.y.value=y;
    const old=end-t6+y-x,now=end-t3+y-x;
    assert.deepEqual([...nodes.wrap.oninput()],[old,old>=26840&&old<=26871?hit:base,
      now,now>=29575&&now<=29645?hit:base]);
    for(const name of ['new','old']){
      assert.equal(nodes[name+'Raw'].textContent.includes('+ 65,536'),wrap);
      const pos=parseFloat(nodes[name+'Pin'].style.left);
      assert.ok(pos>0&&pos<100);
    }
    count++;
  }
}
nodes.reset.onclick();
assert.equal(nodes.x.value,'0');assert.equal(nodes.y.value,'0');
console.log(count,'timestamp combinations and reset passed');

assert.deepEqual([...ctx.readback()],[718,984]);
let pairs=0;
for(let limit=10800;limit<=11000;limit++)for(let bias=-4;bias<=4;bias++)for(const absent of [true,false]){
  nodes.threshold.value=limit;nodes.bias.value=bias;nodes.absent.checked=absent;
  const costs=[...nodes.threshold.oninput()];
  assert.deepEqual(costs,[!absent&&10832+bias<=limit?718:906,!absent&&10986+bias<=limit?1320:984]);
  assert.equal(nodes.bPin.style.display,absent?'none':'block');
  pairs++;
}
nodes.restore.onclick();
assert.deepEqual([...ctx.readback()],[718,984]);
console.log(pairs,'threshold, bias and missing-report combinations passed');
