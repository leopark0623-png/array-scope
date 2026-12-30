// Mock DOM for data and interaction checks. No layout engine is required.
const fs=require('node:fs'),vm=require('node:vm'),assert=require('node:assert/strict');
const html=fs.readFileSync('retry-modes.html','utf8');
function element(){
  return {children:[],appendChild(node){this.children.push(node)},setAttribute(k,v){this[k]=v}};
}
const ui=Object.fromEntries([...html.matchAll(/\bid="(\w+)"/g)].map(x=>[x[1],element()]));
ui.records.textContent=html.split('id="records">')[1].split('</script>')[0];
const model=vm.runInNewContext(html.split('<script>')[1].split('</script>')[0]+
  '\n;({modes,common,key,expand,simulate})',{document:{getElementById:id=>ui[id],createElement:element}});
assert.match(ui.detail.textContent,/163 .*124 .*39 earlier/);
assert.equal(ui.finish.textContent,'84 later');
assert.equal(ui.clocks.textContent,'523 / 607');
assert.equal(ui.cost.textContent,'84 bits per pair · 0 of 20480 cases ambiguous');
assert.equal(ui.outcome.textContent,'607 → 451 · 156 earlier');
ui.loss.onclick();
assert.equal(ui.outcome.textContent,'481 → 759 · 278 later');
assert.match(ui.inspect.textContent,/115 \(phase 51\) → 178/);
ui.error.value='0';ui.error.onchange();
assert.equal(ui.outcome.textContent,'481 → 445 · 36 earlier');
ui.pick.value=1;ui.pick.oninput();
assert.match(ui.inspect.textContent,/52 \(phase 52\) → 76/);
ui.win.onclick();
ui.side.value='0';ui.side.onchange();
assert.equal(ui.outcome.textContent,'523 → 451 · 72 earlier');
ui.lead.onclick();
ui.held.onclick();
assert.match(ui.evidence.textContent,/first VALID 188 · accepted 189 .*11 → none/);
assert.equal(ui.outcome.textContent,'535 → 651 · 116 later');
ui.correct.onclick();
assert.match(ui.evidence.textContent,/11 → 11/);
assert.equal(ui.outcome.textContent,'535 → 495 · 40 earlier');
ui.lagged.value=1;ui.lagged.onchange();
assert.equal(ui.outcome.textContent,'535 → 535 · Same clock');
ui.blind.onclick();
assert.match(ui.evidence.textContent,/13, 14 → 13, 14/);
ui.sensor.value='valid';ui.sensor.onchange();
assert.match(ui.evidence.textContent,/13, 14 → 14/);
assert.equal(ui.outcome.textContent,'457 → 453 · 4 earlier');
ui.win.onclick();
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

if(process.argv.includes('--wait')){
  const {execFileSync}=require('node:child_process');
  let checked=0;
  for(const mask of Object.keys(model.modes)){
    const requests=[],expected=[];
    for(let d=25;d<=64;d++)for(let p=0;p<64;p++){
      for(const gate of [-1,p,(p+63)%64,(p+1)%64]){
        requests.push([mask,d,p,gate].join(' '));
        for(const side of [0,1]){
          const r=model.simulate(mask,d,p,side,gate);
          expected.push([r.commit,...r.issues,...r.returns,...r.waits].join(' '));
        }
      }
    }
    const rows=execFileSync('build/phase-wait',[],{input:requests.join('\n')+'\n',
      encoding:'utf8',maxBuffer:8*1024*1024}).trimEnd().split('\n');
    assert.equal(rows.length,expected.length);
    rows.forEach((line,i)=>assert.equal(line,expected[i],requests[i>>1]+' side '+(i%2)));
    checked+=rows.length;
  }
  assert.equal(checked,163840);
  console.log('Issue, acceptance, wait and commit times match C++ for',checked,'runs');
}

if(process.argv.includes('--learn')){
  const {execFileSync}=require('node:child_process');
  const [sensor,lag]=process.argv.slice(-2);
  let n=0;
  for(const mask of Object.keys(model.modes)){
    const requests=[],expected=[];
    for(let d=25;d<=64;d++)for(let p=0;p<64;p++)for(let offset=-1;offset<=1;offset++){
      const hint=(p+offset+64)%64;
      requests.push([mask,d,p,hint].join(' '));
      for(const side of [0,1]){
        const r=model.simulate(mask,d,p,side,hint,sensor,+lag);
        expected.push([r.commit,...r.issues,...r.returns,...r.history,...r.waits].join(' '));
      }
    }
    const lines=execFileSync('build/phase-wait',[sensor,lag],{input:requests.join('\n')+'\n',
      encoding:'utf8',maxBuffer:8*1024*1024}).trimEnd().split('\n');
    assert.equal(lines.length,expected.length);
    lines.forEach((line,i)=>assert.equal(line,expected[i],requests[i>>1]+' side '+(i%2)));
    n+=lines.length;
  }
  assert.equal(n,122880);
  console.log(sensor,lag,n,'learner timelines and masks matched C++');
}
