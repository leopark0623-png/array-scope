const fs=require("node:fs"),vm=require("node:vm"),assert=require("node:assert/strict");
const html=fs.readFileSync("waits.html","utf8"),map=new Map();
for(const [,id] of html.matchAll(/ id="([a-z]+)"/g))
  map.set(id,{setAttribute(k,v){this[k]=v;}});
for(const name of ['A','B0','B1','B2','B3','C0','C1','C2','C3'])map.set(name,{});
const get=id=>map.get(id);
const ctx=vm.createContext({document:{getElementById:get},assert});
vm.runInContext(fs.readFileSync("examples/waits.js","utf8"),ctx);
vm.runInContext(html.split("<script>")[1].split("</script>")[0],ctx);
vm.runInContext(`
assert.equal(latency.length,16384);
for(let i=0;i<latency.length;i++){
  const v=decode(i),ticks=trace(v);
  assert.equal(code(v),i);
  assert.equal(ticks.port.length,latency[i]);
  assert.equal(ticks.port.filter(e=>e&&e[0]==='wait').length,sum(v));
  assert.equal(ticks.mesh.filter(Boolean).length,12);
}
`,ctx);
const rows=fs.readFileSync("examples/waits.csv","utf8").trim().split("\n").slice(1);
assert.equal(rows.length,20);
for(const row of rows){
  const [b,count,min,max,atMax]=row.split(',').map(Number);
  vm.runInContext('apply(sweep.witnesses['+b+'])',ctx);
  get('worst').onclick();
  assert.equal(get('elapsed').textContent,max);
  assert.equal(get('total').textContent,b);
  assert.equal(get('summary').textContent,atMax+' of '+count+' schedules reach the maximum of '+max+' clocks.');
  assert.equal(vm.runInContext('Math.min(...Object.keys(bins['+b+']))',ctx),min);
}
get('spread').onclick();
assert.equal(get('verdict').textContent,'Met');
get('burst').onclick();
assert.equal(get('verdict').textContent,'Missed');
assert.match(get('detail').textContent,/B1 at 11/);
get('B1').value='2';
get('controls').onchange();
assert.equal(get('verdict').textContent,'Met');
console.log('Checked 16,384 browser timelines and 20 worst-case witnesses');
if(process.argv.includes('--compiled')){
  const {execFileSync}=require('node:child_process');
  const output=execFileSync('./build/waits',['--timeline'],{
    input:'1 3 4 1 2 4 3 0 3 1\n',encoding:'utf8',maxBuffer:3000000
  });
  ctx.recordings=output.trimEnd().split('\n');
  vm.runInContext(`
    const symbol={read:'r',write:'s',drain:'d',wait:'w'};
    assert.equal(recordings.length,latency.length);
    let samples=0;
    for(let i=0;i<latency.length;i++){
      const {mesh,port}=trace(decode(i));
      const text=port.map((e,j)=>{
        const pe=mesh[j]?mesh[j][1][1]:'-';
        return pe+(e?symbol[e[0]]+(e[1]==='A'?'A0':e[1]):'---');
      }).join('');
      assert.equal(text,recordings[i],'clock mismatch for vector '+i);
      samples+=port.length;
    }
  `,ctx);
  console.log("C++ and browser agree on "+vm.runInContext("samples",ctx)+" clock samples");
}
