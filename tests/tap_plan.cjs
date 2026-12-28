const fs=require('node:fs'),vm=require('node:vm'),assert=require('node:assert/strict');
const {execFileSync}=require('node:child_process');
function element(){
  return {children:[],style:{},replaceChildren(){this.children=[]},
          appendChild(node){this.children.push(node)},setAttribute(name,value){this[name]=value}};
}
const html=fs.readFileSync(process.argv[2]||'tap-plan.html','utf8');
if(process.argv[2]) assert.ok(!html.includes('<script src='));
const nodes={};
for(const [,id,rest] of html.matchAll(/ id="(\w+)"([^>]*)>/g)){
  assert.ok(!nodes[id]);
  nodes[id]=element();
  nodes[id].value=rest.match(/value="(\d+)"/)?.[1];
}
const ctx=vm.createContext({document:{getElementById:key=>nodes[key],createElement:element}});
for(const [,src,code] of html.matchAll(/<script(?: src="([^"]+)")?>([\s\S]*?)<\/script>/g))
  vm.runInContext(src?fs.readFileSync(src,'utf8'):code,ctx);
assert.equal(nodes.baseLoss.textContent,1);
assert.equal(nodes.tapCount.textContent,1);
assert.equal(nodes.loss.textContent,0);
assert.equal(nodes.stepOut.textContent,'4 / 5');
nodes.plane.children[7].onclick();
assert.equal(nodes.loss.textContent,1);
assert.match(nodes.reading.textContent,/Silent/);
nodes.prev.onclick();
nodes.jump.onclick();
assert.equal(nodes.stepOut.textContent,'4 / 5');
nodes.restore.onclick();
assert.equal(nodes.loss.textContent,0);
nodes.next.onclick();
assert.equal(nodes.next.disabled,true);
nodes.none.onclick();
nodes.largeCase.onclick();
assert.equal(nodes.loss.textContent,14);
nodes.fixed.onclick();
assert.equal(nodes.tapCount.textContent,105);
nodes.planned.onclick();
assert.equal(nodes.tapCount.textContent,14);
nodes.wideCase.onclick();
assert.equal(nodes.tapCount.textContent,2);
nodes.depth.value=128;
nodes.depth.oninput();
assert.equal(nodes.tapCount.textContent,0);
assert.equal(nodes.jump.disabled,true);
nodes.smallCase.onclick();
const rows=nodes.evidence.children.map(row=>row.children.slice(1).map(c=>c.innerHTML.replace(/<\/?mark>/g,'')));
assert.deepEqual(rows,[['0101001','0101001'],['0111001','0111001'],['0111011','0111101'],['0111011','0111101']]);
const layouts=execFileSync('build/phase-shapes',['--plans'],{encoding:'utf8'}).trim().split('\n');
const fixed=layouts[15].split(' ').map(Number).slice(3);
let misses=0, cases=0;
const pool=new Set();
for(const row of layouts.slice(16)){
  const [h,w,k,...expected]=row.split(' ').map(Number);
  const planned=ctx.positions(h,w,k,'planned'),universal=ctx.positions(h,w,k,'fixed');
  assert.deepEqual([...planned],expected);
  for(const point of planned){
    assert.ok(universal.has(point));
    pool.add(point);
  }
  assert.deepEqual([...universal],fixed.filter(i=>Math.floor(i/16)<h&&i%16<w).sort((a,b)=>a-b));
  for(const taps of [planned,universal]){
    const timeline=ctx.activity(h,w,k,taps);
    assert.equal(timeline.length,h+w+k-2);
    assert.ok(timeline.every(x=>x.input||x.corner||x.count>0));
    if(taps===planned) misses+=timeline.filter(x=>!x.input&&!x.corner).length;
  }
  cases++;
}
assert.equal(cases,32768);
assert.equal(pool.size,105);
assert.equal(misses,4200);
console.log('Checked 32768 tile layouts and fixed subsets, 4200 endpoint misses, interactive edits and replay table');
