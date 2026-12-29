const fs=require('node:fs'),vm=require('node:vm'),assert=require('node:assert/strict');
const html=fs.readFileSync('ready.html','utf8');
assert.doesNotMatch(html,/<script src=/);
const nodes={};
for(const [,id] of html.matchAll(/ id="(\w+)"/g)){
  assert.ok(!nodes[id]);nodes[id]={};
}
const code=html.match(/<script>([\s\S]+?)<\/script>/)[1];
const cases=vm.runInNewContext(code+'\ncases',{document:{getElementById:id=>nodes[id]}});
const {scenario,zero,one,reset,bits,hint,maxima,rows,chart}=nodes;
let visits=0,leaves=0;
assert.equal(cases.length,5);
for(const [i,test] of cases.entries()){
  scenario.value=String(i);scenario.onchange();
  assert.equal(bits.textContent,'···');
  const widths=[...chart.innerHTML.matchAll(/width:([.\d]+)%/g)];
  assert.equal(widths.length,5);
  test.scores.forEach((v,j)=>assert.ok(Math.abs(+widths[j][1]-100*v/Math.max(...test.scores))<1e-8));
  assert.ok(hint.textContent.includes('at most '+test.scores[3]+' clocks.'));
  const prefixes=new Set(test.rows.flatMap(r=>[0,1,2,3].map(t=>r.bits.slice(0,t))));
  for(const prefix of prefixes){
    reset.onclick();
    for(const bit of prefix){
      const button=bit==='1'?one:zero;
      assert.equal(button.disabled,false);
      button.onclick();
    }
    const t=prefix.length;
    assert.equal(bits.textContent,prefix.padEnd(3,'·'));
    const group=test.rows.filter(r=>r.bits.startsWith(prefix));
    for(const [bit,btn] of [[0,zero],[1,one]]){
      assert.equal(btn.disabled,!group.some(r=>r.bits[t]===String(bit)));
    }
    const fields=s=>Array.from(s.matchAll(/<td>([^<]+)<\/td>/g),m=>m[1]);
    assert.deepEqual(fields(rows.innerHTML),Array.from(group).flatMap(r=>[r.mask,...r.costs[t].map(String)]));
    const max=[0,1].map(a=>Math.max(...group.map(r=>r.costs[t][a])));
    assert.deepEqual(fields(maxima.innerHTML),['Worst',...max.map(String)]);
    if(group.every(r=>r.prefix.startsWith(prefix))){
      const score=Math.max(...group.map(r=>r.elapsed));
      assert.ok(hint.textContent.includes('at most '+score+' clocks.'));
      if(group[0].prefix===prefix){
        assert.ok(hint.textContent.startsWith('Launch the '+group[0].action+' test'));
        leaves++;
      }else assert.ok(hint.textContent.startsWith('Observe one more'));
    }
    if(t===3) assert.ok(hint.textContent.includes('at most '+Math.min(...max)+' clocks.'));
    visits++;
  }
}
console.log('Verified',visits,'reachable prefixes and',leaves,'adaptive leaves');
