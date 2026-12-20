const assert=require('node:assert/strict'), vm=require('node:vm'), fs=require('node:fs');
const html=fs.readFileSync('storage.html','utf8'), nodes=new Map();
for(const [,id] of html.matchAll(/ id="([a-z]+)"/g))
  nodes.set(id,{setAttribute(k,v){this[k]=v}});
const get=id=>nodes.get(id);
get("budget").value=12;
get("due").value=57;
const ctx=vm.createContext({document:{getElementById:get},assert});
ctx.csv=fs.readFileSync('examples/storage.csv','utf8').trim().split('\n').slice(1)
  .map(line=>line.split(',').slice(0,8).map(Number));
vm.runInContext(fs.readFileSync('examples/storage.js','utf8'),ctx);
vm.runInContext(html.split('<script>')[1].split('</script>')[0],ctx);
vm.runInContext(`
assert.equal(study.runs,1315116);
assert.ok(get('left').innerHTML.includes("1 of 2179 patterns miss"));
assert.ok(get('right').innerHTML.includes("0 of 729 patterns miss"));
assert.ok(get('answer').textContent.startsWith("7 B minimum"));
for(const [button,title] of [['clear','A wins'],['tie','Tie'],['flip','B wins']]){
  get(button).onclick();
  assert.ok(get('verdict').textContent.startsWith(title));
}
for(let b=0;b<=14;b++){
  get('budget').value=b;
  get('budget').oninput();
  const points=csv.filter(r=>r[0]===b).map(r=>r.slice(1));
  assert.equal(JSON.stringify(points),JSON.stringify(study.points[b]));
  for(const split of study.splits){
    const v=split[b];
    assert.equal(worst(v),worst(split[0])+v.waits.reduce((x,y)=>x+y,0)-v.hidden);
    let counts=[1];
    for(let i=0;i<v.traffic;i++){
      const old=counts;
      counts=Array.from({length:old.length+2},(_,j)=>(old[j]||0)+(old[j-1]||0)+(old[j-2]||0));
    }
    assert.equal(Object.values(v.counts).reduce((x,y)=>x+y),counts.slice(0,b+1).reduce((x,y)=>x+y));
  }
  for(let d=46;d<=60;d++){
    get('due').value=d;
    get('due').oninput();
    const low=Math.min(...points.filter(v=>v[6]<=d).map(v=>v[0]));
    assert.ok(get('answer').textContent.startsWith(isFinite(low)?low+' B minimum':'No allocation'));
    assert.equal(get('points').innerHTML.split('class="best"').length-1,Number(isFinite(low)));
    for(let i=0;i<2;i++){
      const late=worst(study.splits[i][b])>d;
      assert.equal(get(i?'right':'left').innerHTML.includes("Miss by"),late);
    }
  }
}
`,ctx);
console.log('Storage explorer checked 225 budget and deadline combinations');
