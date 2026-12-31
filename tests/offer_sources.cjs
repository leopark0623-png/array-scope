const assert = require('node:assert/strict');
const html = require('node:fs').readFileSync('byte-replay.html','utf8');
const nodes = {};
for (const [,id] of html.matchAll(/ id="(\w+)"/g)) nodes[id]={};
nodes.offerData.textContent=html.split('id="offerData">')[1].split('</script>')[0];
const {cases,totals}=JSON.parse(nodes.offerData.textContent);
assert.deepEqual(totals,{all:[570,182,8,8],blocked:[570,180,8,0],late:[570,180,8,8]});
assert.equal(cases.length,6);
for (const key of ['when','retry']){
  nodes[key].value=html.split('id="'+key+'">')[1].match(/option value="(\w+)"/)[1];
}
require('node:vm').runInNewContext(html.split('<script>')[2].split('</script>')[0],{
  document:{getElementById:id=>nodes[id]}
});
assert.match(nodes.diagnosis.textContent,/96.*All bus bytes match/);
for(const when of ['late','blocked','all']){
  nodes.when.value=when;
  nodes.when.onchange();
  for(const retry of ['changed','same']){
    nodes.retry.value=retry;
    nodes.retry.onchange();
    const t=when==='late'?97:96;
    const changed=retry==='changed';
    assert(nodes.diagnosis.textContent.includes('clock '+t+'.'));
    assert(nodes.diagnosis.textContent.includes(changed?'differs at '+t:'All bus bytes match'));
    const rows=nodes.edges.innerHTML.split('</tr>').slice(0,-1);
    assert.equal(rows.length,4);
    assert.match(rows[0],/>48<.*Held.*G0 @ 48.*0400/);
    assert.match(rows[1],/>49<.*Reset/);
    assert.match(rows[2],/>96<.*Held.*G1 @ 96/);
    assert.match(rows[3],/>97<.*Accept.*G1 @ 96.*G1 @ 97/);
    for(const i of [2,3]){
      const stale=when==='all'||(when==='late'?i===3:i===2);
      assert.equal((rows[i].match(/class="bad"/g)||[]).length,stale?1+Number(changed):0);
      assert.equal(rows[i].includes('G0 @ 48'),stale);
    }
    assert(nodes.matrixResult.textContent.includes('observed '+
      (changed?(when==='blocked'?-124:-65532):4)+' ·'));
  }
}
console.log('Verified both input choices and three producer faults across four edges');
