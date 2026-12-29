const fs=require('node:fs'),vm=require('node:vm'),assert=require('node:assert/strict');
const html=fs.readFileSync('input-watch.html','utf8');
assert.doesNotMatch(html,/<script src=/);
const nodes={};
for(const [,id] of html.matchAll(/ id="(\w+)"/g)){
  assert.ok(!nodes[id]);nodes[id]={};
}
for(const [,id,opts] of html.matchAll(/<select id="(\w+)">(.+?)<\/select>/g)){
  nodes[id].values=Array.from(opts.matchAll(/<option(?: value="([^"]+)")?>([^<]+)/g),m=>m[1]||m[2]);
  nodes[id].value=nodes[id].values[0];
}
const code=html.match(/<script>([\s\S]+?)<\/script>/)[1];
vm.runInNewContext(code,{document:{getElementById:id=>nodes[id]}});
const {job,policy,pattern,fault,ref,actual,status,detail}=nodes;
assert.match(status.textContent,/clock 10, lane 0/);
assert.match(actual.innerHTML,/<td>10<\/td><td>6<\/td><td>2<\/td>/);
let count=0,flags=0,silent=0;
function visit(controls){
  if(controls.length){
    const [n,...rest]=controls;
    for(const v of n.values){n.value=v;n.onchange();visit(rest)}
    return;
  }
  const sums={bytes:4,retry:5,equal:4,different:59};
  assert.ok(ref.innerHTML.includes('Sum '+sums[job.value]+'<'));
  const marked=actual.innerHTML.includes('class="changed"');
  const unchanged=status.textContent.includes('sum matches');
  assert.equal(marked,status.className==='alert');
  if(policy.value==='drain')assert.equal(actual.innerHTML,ref.innerHTML);
  if(marked){
    const t={'1,1,5':10,'3,1,9':14,'1,1,7':16}[pattern.value];
    assert.ok(status.textContent.includes('clock '+t+','));
    if(fault.value==='both')assert.ok(detail.textContent.endsWith('issue 2'));
    flags++;silent+=Number(unchanged);
  }
  for(const card of [ref,actual]){
    assert.doesNotMatch(card.innerHTML,/undefined|NaN/);
    const terms=Array.from(card.innerHTML.matchAll(/<td>(-?\d+) × (-?\d+)<\/td>/g));
    assert.equal(terms.length,2);
    const total=terms.reduce((s,m)=>s+m[1]*m[2],0);
    assert.ok(card.innerHTML.includes('Sum '+total+'<'));
    if(card===actual)assert.equal(unchanged,total===sums[job.value]);
  }
  count++;
}
visit([job,policy,pattern,fault]);
assert.deepEqual([count,flags,silent],[48,20,10]);
console.log('Verified all 48 captured comparisons with a mock DOM');
