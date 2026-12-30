// Mock DOM for data and interaction checks. No layout engine is required.
const fs=require('node:fs'),vm=require('node:vm'),assert=require('node:assert/strict');
const html=fs.readFileSync('retry-modes.html','utf8');
function element(){
  return {children:[],appendChild(node){this.children.push(node)},setAttribute(k,v){this[k]=v}};
}
const ui=Object.fromEntries([...html.matchAll(/\bid="(\w+)"/g)].map(x=>[x[1],element()]));
ui.records.textContent=html.split('id="records">')[1].split('</script>')[0];
const model=vm.runInNewContext(html.split('<script>')[1].split('</script>')[0]+
  '\n;({modes,common,key,expand})',{document:{getElementById:id=>ui[id],createElement:element}});
assert.match(ui.detail.textContent,/163 .*124 .*39 earlier/);
assert.equal(ui.finish.textContent,'84 later');
assert.equal(ui.clocks.textContent,'523 / 607');
assert.equal(ui.cost.textContent,'84 bits per pair · 0 of 20480 cases ambiguous');
ui.bars.children[6].onclick();
assert.match(ui.detail.textContent,/Grant 7 .*42 later/);
ui.alias.onclick();
assert.match(ui.answer.textContent,/Ambiguous .*None.*#3/);
assert.match(ui.cost.textContent,/60 bits per pair · 2207 of 20480/);
const samples=()=>ui.slots.children.map(x=>x.innerHTML);
const before=samples();
ui.other.onclick();
assert.deepEqual(samples(),before);
assert.equal(ui.first.textContent,'#3');
ui.common.onclick();
assert.equal(ui.other.disabled,true);
assert.equal(ui.answer.textContent,'Resolved · #3');
for(const j of model.common){
  ui.slots.children[j-1].onclick();
  assert.doesNotMatch(ui.cost.textContent,/· 0 of/);
  ui.slots.children[j-1].onclick();
}
for(const j of model.common)ui.slots.children[j-1].onclick();
assert.match(ui.cost.textContent,/^0 bits per pair · 20480 of/);
ui.common.onclick();
let count=0,early=0,late=0,won=0;
const words=new Map();
for(const [mask,mode] of Object.entries(model.modes)){
  assert.equal(mode.cases.length,2560);
  ui.ready.value=mask;ui.ready.onchange();
  for(const [i,row] of mode.cases.entries()){
    ui.delay.value=25+Math.floor(i/64);ui.phase.value=i%64;ui.phase.oninput();
    const {a,b}=row;
    for(const t of [a,b]){
      assert.equal(t.length,16);
      assert.ok(t.every((v,j)=>v>(j?t[j-1]:0)));
      assert.ok(t.slice(0,15).every(v=>mask[v%mask.length]==='1'));
    }
    const first=a.slice(0,15).findIndex((x,j)=>x>b[j])+1;
    const word=model.key(row);
    if(words.has(word))assert.equal(words.get(word),first);
    words.set(word,first);
    assert.equal(ui.answer.textContent,'Resolved · '+(first?'#'+first:'None'));
    assert.equal(ui.clocks.textContent,a[15]+' / '+b[15]);
    if(first){early++;if(b[15]>a[15])late++;if(b[15]<a[15])won++}
    count++;
  }
  ui.local.onclick();
  assert.equal(ui.cost.textContent,mode.slots.length*12+' bits per pair · 0 of 2560 cases ambiguous');
  ui.common.onclick();
}
assert.deepEqual([count,words.size,early,won,late],[20480,2938,1431,1013,100]);
assert.throws(()=>model.expand('_'));
assert.throws(()=>model.expand('1'.repeat(33)));
console.log('Viewer checked',count,'pairs,',words.size,'words,',late,'early responses with later commits');
