'use strict';
const fs=require('node:fs'),vm=require('node:vm'),assert=require('node:assert/strict');
const read=p=>fs.readFileSync(p,'utf8'),html=read('trace-reader.html');
const nodes=new Map([...html.matchAll(/ id="([\w-]+)"/g)].map(m=>[m[1],{}]));
const get=id=>nodes.get(id),mode=get('budgetMode'),edge=get('budgetEdge');
mode.value=html.match(/id="budgetMode">[^]*?<option value="(\d+)" selected>/)[1];
const scripts=[...html.matchAll(/<script src="(examples\/trace_budget[^"]*)"/g)].map(m=>read(m[1]));
assert.equal(scripts.length,2);
const data=vm.runInNewContext(scripts.join('\n')+'\ntraceBudget',{document:{getElementById:get}});
const file='examples/trace_budget.svg',plot=()=>get('budgetChart').innerHTML;
if(process.argv.includes('--write'))fs.writeFileSync(file,plot()+'\n');
assert.equal(read(file),plot()+'\n');
assert.match(get('budgetSummary').textContent,/45 clocks earlier.*247 → 202/);
assert.equal(data.series.length,3);
for(const [i,{rows,prefix}] of data.series.entries()){
  mode.value=String(i);
  mode.onchange();
  assert.equal(Number(edge.value),[62,90,101][i]);
  if(i===2)assert.match(get('budgetSummary').textContent,/25 clocks later.*352 → 377/);
  assert.equal(Number(edge.max)-Number(edge.min)+1,[65,48,79][i]);
  assert.equal(rows.length,Number(edge.max)-Number(edge.min)+1);
  for(const [t,...jobs] of rows){
    edge.value=String(t);
    edge.oninput();
    assert.doesNotMatch(plot(),/undefined|NaN|Infinity/);
    assert.ok(plot().includes('reset edges '+[...prefix,t].join(', ')+'</title>'));
    const records=get('budgetRows').innerHTML.split('</tr>');
    assert.equal(records.length,5);
    for(const [k,[pub,end,holds,ids,stale,issued]] of jobs.entries()){
      assert.ok(pub<=end && end<=(i===2?500:300));
      assert.equal(pub-holds,132);
      assert.ok(plot().includes('>'+pub+'</text>') && plot().includes('>'+end+'</text>'));
      assert.ok(records[k].includes('<td>'+ids+'</td><td>'+(stale.join(', ')||'None')+'</td>'));
      for(const [time,seq,id] of issued){
        assert.ok(time>t && records[k].includes(time+' · R'+seq+' · ID'+id));
      }
    }
  }
}
console.log('Checked 192 reset positions and 768 trace summaries');
