const assert=require('node:assert/strict');
const vm=require('node:vm');
const html=require('node:fs').readFileSync('byte-replay.html','utf8');
const nodes={};
for(const [,id] of html.matchAll(/ id="(\w+)"/g)){
  assert(!nodes[id]);
  nodes[id]={selectedIndex:0,setAttribute(key,v){this[key]=v}};
}
for(const id of ['runs','offerData','pairData']){
  nodes[id].textContent=html.split('id="'+id+'">')[1].split('</script>')[0];
}
for(const id of ['when','retry','variant']){
  nodes[id].value=html.split('id="'+id+'">')[1].match(/option value="(\w+)"/)[1];
}
const ctx=vm.createContext({document:{getElementById:id=>nodes[id]}});
for(const [,src] of html.matchAll(/<script>([\s\S]*?)<\/script>/g)) vm.runInContext(src,ctx);
const n=nodes;
assert.match(n.finding.textContent,/547 · ready 1 → 0/);
const runs=JSON.parse(n.pairData.textContent);
let checked=0;
for(const [i,run] of runs.entries()){
  n.variant.value=String(i);
  n.variant.onchange();
  assert.match(n.finding.textContent,[/133 clocks match/,/547 · ready/,/542 · byte 128 → 129/,/Coverage differs at clock 540/,/133 clocks match/][i]);
  if(i===3) assert.match(n.plan.textContent,/535 rejected, 536 accepted.*536.*658/);
  if(i===4) assert.match(n.plan.textContent,/536 cut off.*538.*674/);
  n.firstStore.onclick();
  assert.equal(+n.cursor.textContent,[563,567,563,558,563][i]);
  if(!n.firstDiff.disabled) n.firstDiff.onclick();
  for(let t=Number(n.tick.min);t<=Number(n.tick.max);++t){
    n.tick.value=String(t);n.tick.oninput();
    assert.equal(+n.cursor.textContent,t);
    assert.equal(n.earlier.disabled,t===Number(n.tick.min));
    assert.equal(n.later.disabled,t===Number(n.tick.max));
    const x=runs[0].rows[t-542],y=run.rows[t-run.rows[0][0]];
    if(!x||!y) assert.match(n.offers.innerHTML,/Outside capture/);
    else assert.equal(n.offers.innerHTML.includes('class="bad"'),x.join()!==y.join());
    checked++;
  }
}
n.loadBase.onclick();
const text=n.paste.value;
function check(s,pattern,hidden=false){
  n.paste.value=s;n.readCsv.onclick();
  assert.match(n.finding.textContent,pattern);
  assert.equal(n.view.hidden,hidden);
}
check(text.replaceAll('\n','\r\n')+'\r\n',/133 clocks match/);
check(text.replace(',128,',',129,'),/542 · byte/);
check(text.replace('547,0,A,0,0,1','547,0,A,0,0,0'),/547 · ready/);
n.earlier.onclick();assert.equal(n.cursor.textContent,'546');
n.later.onclick();assert.equal(n.cursor.textContent,'547');
check(text.split('\n').slice(0,-1).join('\n'),/Coverage differs at clock 674/);
for(const bad of ['',text.replace(',128,',',256,'),text.replace('545,','546,'),text.replace(',A,',',<img>,'),
                  text.replace(',128,',',X,'),text.replace(',0,128,',',2,128,'),text+'\n1,2']){
  check(bad,/Invalid capture/,true);
}
assert.match(n.stage.textContent,/Clock/);
assert.match(n.diagnosis.textContent,/96/);
console.log(checked,'clock views across five runs, local CSV and prior panels passed in a mock DOM');
