const fs=require('node:fs'),vm=require('node:vm'),assert=require('node:assert/strict');
function element(){
  return {children:[],replaceChildren(){this.children=[]},appendChild(el){this.children.push(el)},setAttribute(k,v){this[k]=v}};
}
const path=process.argv[2]||'masked.html';
const html=fs.readFileSync(path,'utf8');
if(process.argv[2]) assert.ok(!html.includes('<script src='));
const nodes={};
for(const [,id] of html.matchAll(/ id="(\w+)"/g)){
  assert.ok(!nodes[id]);
  nodes[id]=element();
}
nodes.views.children=Array.from(html.match(/id="views">(.*?)<\/div>/)[1].matchAll(/<button>/g),element);
const ctx=vm.createContext({document:{getElementById:id=>nodes[id],createElement:element}});
for(const [,src,code] of html.matchAll(/<script(?: src="([^"]+)")?>([\s\S]*?)<\/script>/g))
  vm.runInContext(src?fs.readFileSync(src,'utf8'):code,ctx);
const data=vm.runInContext('maskedStudy',ctx);
assert.equal(nodes.views.children.length,3);
assert.match(nodes.time.textContent,/local clock 2 · replay 34 · stream 100/);
assert.match(nodes.info.textContent,/reference -252 · observed 260 · difference \+512/);
nodes.next.onclick();
assert.match(nodes.time.textContent,/Hold.*101/);
nodes.prev.onclick();
assert.equal(nodes.seek.value,2);
let samples=0;
data.variants.forEach(({trial},i)=>{
  nodes.views.children[i].onclick();
  assert.equal(nodes.views.children[i]['aria-pressed'],'true');
  assert.equal(nodes.seek.value,trial.first.clock);
  trial.frames.forEach((f,t)=>{
    nodes.seek.oninput({target:{value:String(t)}});
    if(i===0 && t) assert.ok(nodes.time.textContent.endsWith('stream '+data.absolute[t]));
    nodes.mesh.children.forEach((b,p)=>{
      assert.equal(b.disabled,![0,1,3,4].includes(p));
      if(b.disabled) return;
      b.onclick();
      const ref=f[3][p][4], obs=(f[4][p]||f[3][p])[4];
      assert.equal(nodes.info.textContent,'PE ('+Math.floor(p/3)+','+(p%3)+') · reference '+ref+
                   ' · observed '+obs+' · difference '+(obs>ref?'+':'')+(obs-ref));
      assert.ok(!/NaN|Infinity/.test(nodes.chart.innerHTML));
      assert.equal(b['aria-pressed'],'true');
      samples++;
    });
  });
  nodes.last.onclick();
  nodes.next.onclick();
  assert.equal(nodes.seek.value,trial.frames.length-1);
  assert.equal(nodes.mesh.children.filter(b=>b.className==='bad').length,i===1?3:0);
  nodes.first.onclick();
  assert.equal(nodes.seek.value,trial.first.clock);
});
assert.equal(samples,100);
nodes.pair.onclick();
assert.match(nodes.verdict.textContent,/false pass/);
nodes.three.onclick();
assert.match(nodes.verdict.textContent,/shortest/);
nodes.all.onclick();
assert.ok(nodes.terms.children[1].disabled);
for(let m=0;m<512;m++){
  if(!(m&2))continue;
  nodes.terms.children.forEach((el,k)=>{
    if((el['aria-pressed']==='true')!==!!(m&(1<<k))) el.onclick();
  });
  const values=Array.from(nodes.errors.innerHTML.matchAll(/&nbsp; ([+-]?\d+)<\/div>/g),x=>Number(x[1]));
  assert.deepEqual(values,Array.from(data.residuals[m]));
  assert.equal(nodes.verdict.className,values.some(Boolean)?'bad':'');
}
console.log('Verified 100 active PE selections and all 256 subset outcomes');

// Section 03 uses a separate pin decoder and clocked simulator.
const ex=vm.runInContext('captureExamples',ctx);
const reader=vm.runInContext('captureReader',ctx);
assert.equal(ex.original,fs.readFileSync('examples/masked-pins.txt','utf8'));
assert.equal(ex.injected,fs.readFileSync('examples/masked-observed.csv','utf8'));
assert.equal(nodes.pinText.value,ex.shifted);
for(const [name,fixed,actual] of [['clean',0,0],['injected',4,4],['moved',9,0],['both',9,4]]){
  nodes[name].onclick();
  assert.ok(nodes.differences.textContent.includes('original pins '+fixed+' · supplied pins '+actual+'.'));
  assert.equal(nodes.registerRows.children.length,9);
  assert.equal(nodes.captureSteps.children.length,6);
  assert.equal(nodes.captureResult.hidden,false);
  if(actual){
    assert.match(nodes.differences.textContent,/clock 1, PE \(0,0\) · sum/);
    assert.equal(nodes.registerRows.children[0].children[5].textContent,
                 name==='injected'?'-256 → 256':'-254 → 258');
    nodes.captureSteps.children[5].onclick();
    assert.match(nodes.edgeTitle.textContent,/Clock 5 .* 0 \/ 9/);
  }
}
function change(csv,i,k,value){
  const rows=csv.split('\n'), fields=rows[i+1].split(',');
  fields[k]=value;
  rows[i+1]=fields.join(',');
  return rows.join('\n');
}
for(let i=0;i<54;i++) for(let k=0;k<5;k++){
  const old=Number(ex.clean.split('\n')[i+1].split(',')[k+3]);
  const csv=change(ex.clean,i,k+3,old===0?1:0);
  const r=reader.check(ex.original,csv);
  assert.equal(r.mismatch.length,1);
  assert.equal(r.mismatch[0],r.samples[i]);
  assert.equal(r.mismatch[0].differences.join(),reader.fields[k]);
  assert.equal(r.counts[Math.floor(i/9)],1);
}
for(const sum of [-2147483648,2147483647]){
  assert.equal(reader.check(ex.original,change(ex.clean,53,7,sum)).mismatch.length,1);
}
assert.equal(reader.check(ex.original.trimEnd(),ex.clean.replaceAll('\n','\r\n')).mismatch.length,0);
function reject(pinText,csvText){
  nodes.injected.onclick();
  nodes.pinText.value=pinText;
  nodes.csvText.value=csvText;
  nodes.csvText.oninput();
  assert.ok(nodes.captureResult.hidden);
  nodes.inspect.onclick();
  assert.match(nodes.captureStatus.textContent,/^Cannot compare/);
  assert.ok(nodes.captureResult.hidden);
  assert.equal(nodes.registerRows.children.length+nodes.captureSteps.children.length,0);
  assert.equal(nodes.differences.textContent,'');
}
for(const corrupt of [
  ex.original.replace('6','5'),ex.original.replace('1 0 2','0 0 2'),
  ex.original.replace('1 2 2','0 2 2'),ex.original.replace('3 3','1 3'),
  ...['0x80','080','FF','xx','180','10080','-1','8 0'].map(x=>ex.original.replace('80',x)),
  ex.original.replace('700','701'),ex.original.replace('fe00','feff'),ex.original+'\n'
]) reject(corrupt,ex.injected);
for(const corrupt of [
  ex.injected.replace('sum','total'),ex.injected.slice(0,-18),ex.injected+'\n',
  ex.injected+'0,'.repeat(4100),ex.injected.replace('\n','\r'),
  ...[[0,4],[1,1],[2,0],[3,2],[4,128],[5,-1],[6,-129],[7,'1.0'],[7,'x'],[7,'z'],
      [7,2147483648],[7,-2147483649],[7,'1e2'],[7,'<b>']].map(([k,v])=>change(ex.injected,53,k,v))
]) reject(ex.original,corrupt);
async function loadTests(){
  const file=text=>({size:text.length,arrayBuffer:async()=>Buffer.from(text)});
  const pick=(el,f)=>{el.files=[f];return el.onchange()};
  const {pinFile,csvFile,inspect,pinText,csvText,captureResult,captureStatus}=nodes;
  let resolve;
  const slow=()=>({size:100,arrayBuffer:()=>new Promise(done=>{resolve=done})});
  const old=pick(pinFile,slow());
  await pick(csvFile,file(ex.clean));
  assert.ok(inspect.disabled);
  inspect.onclick();
  assert.ok(captureResult.hidden);
  await pick(pinFile,file(ex.original));
  resolve(Buffer.from(ex.shifted));
  await old;
  assert.equal(pinText.value,ex.original);
  assert.ok(!inspect.disabled);
  inspect.onclick();
  assert.match(captureStatus.textContent,/Original inputs · Registers agree/);
  const abandoned=pick(csvFile,slow());
  nodes.both.onclick();
  resolve(Buffer.from(ex.clean));
  await abandoned;
  assert.equal(csvText.value,ex.both);
  assert.match(captureStatus.textContent,/Changed inputs · Registers disagree/);
  const edit=pick(pinFile,slow());
  pinText.value=ex.original;
  pinText.oninput();
  resolve(Buffer.from(ex.shifted));
  await edit;
  assert.equal(pinText.value,ex.original);
  for(const f of [{size:8193},file('é'),file('x\ry'),{size:1,arrayBuffer:async()=>{throw Error('read error')}}]){
    await pick(csvFile,f);
    assert.equal(csvText.value,'');
    assert.ok(captureResult.hidden);
    assert.match(captureStatus.textContent,/Cannot load CSV/);
  }
  console.log('Verified 4 example pairs, 270 isolated field changes, invalid data and delayed file reads');
}


// Both captures disagree with the fixed reference at exactly the same sites.
const sites=csv=>reader.check(ex.original,csv).mismatch.map(s=>s.clock+s.pe).join('|');
assert.equal(sites(ex.moved),sites(ex.both));
for(const mode of ['moved','both']){
  nodes[mode].onclick();
  const fixed=[0,1,2,2,2,2], conditioned=mode==='both'?[0,1,2,1,0,0]:Array(6).fill(0);
  nodes.captureSteps.children.forEach((button,t)=>{
    assert.equal(button.children[0].textContent,fixed[t]+' / '+conditioned[t]);
    button.onclick();
    assert.equal(button['aria-pressed'],'true');
    const rows=nodes.registerRows.children.filter(row=>row.children.some(c=>c.className==='delta'));
    assert.equal(rows.length,conditioned[t]);
  });
}
// The late run catches up at clock 5. Model agreement on this edge must
// never suppress the independent previous-sample comparison.
for(const [key,first,move] of [['held',null,null],['early',3,3],['late',4,5],['inherited',1,null]]) {
  nodes[key].onclick();
  assert.equal(nodes.allowHolds.checked,true);
  assert.equal(nodes.captureSteps.children.length,8);
  const r=reader.check(ex.schedule,ex[key],true);
  assert.equal(r.mismatch[0]?.clock??null,first);
  assert.equal(r.movement[0]?.clock??null,move);
  assert.equal(r.movement.length,move?4:0);
  assert.equal(r.changes.length,0);
  assert.match(nodes.holdSummary.textContent,/2 holds/);
  for(const [t,b] of nodes.captureSteps.children.entries()){
    b.onclick();
    assert.equal(nodes.transition.hidden,![3,5].includes(t));
    assert.ok(nodes.edgeTitle.textContent.includes('Clock '+t+' · '+r.schedule[t].kind));
    if(t===move) assert.equal(b.children[1].textContent,'Changed');
  }
}
nodes.zeroLate.onclick();
assert.match(nodes.differences.textContent,/supplied pins 1.*clock 4, PE .*e_valid, s_valid/);
assert.equal(nodes.registerRows.children[4].children[1].textContent,'1 → 0');
assert.equal(nodes.registerRows.children[4].children[5].textContent,'0');
nodes.captureSteps.children[5].onclick();
assert.equal(nodes.registerRows.children[4].children[1].textContent,'0 → 1');
nodes.late.onclick();
const sumCell=()=>nodes.registerRows.children[0].children[5];
assert.equal(sumCell().textContent,'-243 → -251');
nodes.captureSteps.children[5].onclick();
assert.match(nodes.edgeTitle.textContent,/hold · 3 of 5 advances · 0 \/ 9/);
assert.equal(sumCell().className,'unstable');
assert.equal(sumCell().textContent,'-251 → -243');
nodes.comparison.onclick();
assert.equal(sumCell().textContent,'-243');
nodes.transition.onclick();
assert.equal(sumCell().className,'unstable');
nodes.inherited.onclick();
nodes.captureSteps.children[3].onclick();
assert.match(nodes.heldDetail.textContent,/All registers held/);
assert.equal(sumCell().className,'delta');
nodes.transition.onclick();
assert.ok(!sumCell().className);
nodes.allowHolds.checked=false;
nodes.allowHolds.onchange();
assert.ok(nodes.captureResult.hidden);
nodes.inspect.onclick();
assert.match(nodes.captureStatus.textContent,/Enable holds/);
const hold='0 0 2 2 0 0 0 0';
for(const invalid of [
  ex.schedule.replace(hold,'0 0 2 2 1 0 0 0'),
  ex.schedule.replace(hold,'0 0 2 2 0 0 0 1'),
  ex.schedule.replace(hold,'1 0 2 2 0 0 0 0'),
  ex.schedule.replace(hold,'0 0 2 3 0 0 0 0'),
  ex.schedule.replace('0 1 2 2 0 0 0 0',hold),
  ex.schedule.replace(hold,'0 1 2 2 3 3 0 0'),
  ex.schedule.replace('8\n','13\n'+(hold+'\n').repeat(5))
]) assert.throws(()=>reader.check(invalid,ex.held,true));
assert.throws(()=>reader.check(ex.schedule,change(ex.early,71,7,'x'),true),/Invalid sum/);
assert.throws(()=>reader.check(ex.schedule,ex.clean,true),/73 lines/);
const moved=reader.check(ex.schedule.replace('5f8','5f9'),ex.held,true);
assert.equal(moved.changes.length,1);
assert.equal(moved.changes[0].clock,4);
assert.equal(moved.baseline,0);
assert.ok(moved.mismatch.length);
assert.equal(moved.movement.length,0);
// Isolate a missing (+8) or duplicated MAC at resume without altering links.
for(const wrong of [-251,-235]){
  const r=reader.check(ex.schedule,change(ex.held,36,7,wrong),true);
  assert.equal(r.mismatch.length,1);
  assert.equal(r.mismatch[0].clock,4);
  assert.equal(r.movement[0].clock,5);
  assert.equal(r.movement[0].moved.join(),'sum');
}
console.log('Verified timing controls, inherited errors, recovery, skipped and repeated resume MACs');

assert.match(nodes.phaseFinding.textContent,/stream 29 · replay 9 .*early.*549 PE samples match/);
assert.match(nodes.phaseExplain.textContent,/110 · recorded 100/);
assert.equal(nodes.phaseInputs.children.length,4);
assert.equal(nodes.phaseWindows.children.length,18);
for(const [i,b] of nodes.phaseInputs.children.entries()){
  b.onclick();
  const expected=[10,[18,18,10,0][i],[18,0,18,0][i],i===3?10:18,18];
  assert.deepEqual(nodes.phaseBars.children.map(row=>row.children[1].value),expected);
  assert.equal(nodes.phaseWindows.children.filter(w=>w.textContent.endsWith('≡')).length,i===3?8:0);
  for(const button of nodes.phaseWindows.children){
    button.onclick();
    const rows=nodes.phaseRows.children.map(row=>row.children.map(c=>c.textContent));
    assert.equal(rows.length,3);
    assert.equal(String(rows[1][0]),button.textContent.split(' ')[0]);
    assert.equal(rows[0][5],rows[0][6]);
    assert.notEqual(rows[1][5],rows[1][6]);
    assert.equal(rows[2][5],rows[2][6]);
    for(const j of [1,2]){
      assert.equal(rows[j][1]==='Advance',rows[j][5]!==rows[j-1][5]);
      assert.equal(rows[j][2]==='Advance',rows[j][6]!==rows[j-1][6]);
    }
  }
}
console.log('Verified all 72 depth-nine timing comparisons');
loadTests().catch(e=>{console.error(e);process.exitCode=1});

assert.equal(nodes.evwindows.children.length,19);
assert.match(nodes.evResult.textContent,/Ambiguous.*draining/);
let combinations = 0;
for(const [w,windowButton] of nodes.evwindows.children.entries()){
  windowButton.onclick();
  for(const [mode,button] of nodes.evsignals.children.entries()){
    button.onclick();
    for(const [cause,capture] of nodes.evcaptures.children.entries()){
      capture.onclick();
      for(const [mask,drop] of nodes.evdrops.children.entries()){
        drop.onclick();
        const rows = nodes.evRows.children.map(r=>r.children.slice(1).map(c=>c.textContent));
        const clock = Number(windowButton.textContent);
        const visible = w!==18 && mask!==3 && [false,![34,35].includes(clock),
          ![22,23,67,68,100,130,131].includes(clock),true][mode];
        assert.equal(nodes.evResult.className,visible?'decided':'uncertain');
        const verdict = visible ? ['Phase bit flipped','Hold moved'][cause] : 'Ambiguous';
        assert.ok(nodes.evResult.textContent.startsWith(verdict));
        assert.deepEqual(rows[0],rows[1].slice().reverse());
        assert.deepEqual(rows[5],rows[3+cause].map((x,i)=>mask&(1<<i)?'?':x));
        if(w===18)assert.match(nodes.evClocks.textContent,/K = 1 .*stream 6–7/);
        combinations++;
      }
    }
  }
}
assert.equal(combinations,608);
console.log('Verified 608 combinations of fault, window, signal and missing samples');
