'use strict';
const fs=require('node:fs'), vm=require('node:vm'), assert=require('node:assert/strict');
const read=p=>fs.readFileSync(p,'utf8');
const page=read('reset-origin.html');
const ids=[...page.matchAll(/ id="(\w+)"/g)].map(m=>m[1]);
const dom=new Map(ids.map(id=>[id,{}]));
assert.equal(ids.length,dom.size);
const get=id=>dom.get(id);
get('budget').value='16';
get('period').value='8';
get('group').value='pairs';
const scripts=[...page.matchAll(/<script src="([^"]+)"/g)].map(m=>read(m[1]));
assert.equal(scripts.length,4);
const data=vm.runInNewContext(scripts.join('\n')+'\nvisibilityData',{document:{getElementById:get}});
const svg='examples/visibility.svg';
if(process.argv.includes('--write')) fs.writeFileSync(svg,get('curve').innerHTML+'\n');
assert.equal(read(svg),get('curve').innerHTML+'\n');
assert.match(get('missing').textContent,/297 of 2416.*868 of 2111/);
assert.match(get('scope').textContent,/0 and 339/);
assert.match(get('changes').innerHTML,/49.*Yes.*No/);
for (const group of ['pairs','triples']) {
  get('group').value=group;
  get('group').onchange();
  for (const period of [5,8]) {
    get('period').value=String(period);
    get('period').onchange();
    const s=data[period][group], r=s.longest;
    const delays=s.delays.flatMap(([t,n])=>Array(n).fill(t));
    assert.equal(delays.length,s.active);
    assert.equal(Math.max(...delays),r.first-r.origin);
    assert.ok(s.min_slack>=0);
    for (let k=0;k<=50;k++) {
      get('budget').value=String(k);
      get('budget').oninput();
      const hidden=delays.filter(t=>t>k).length;
      assert.ok(get('curve').innerHTML.includes(hidden+' / '+s.active+' hidden'));
      assert.equal(get('verdict').textContent.includes('Pending'),k<r.first-r.origin);
      assert.equal(get('sample').textContent.includes('observed'),k>=r.first-r.origin);
      assert.equal((get('changes').innerHTML.match(/Yes/g)||[]).length,r.revisions.filter(([t])=>t<=k+r.origin).length);
    }
  }
  get('cover').onclick();
  assert.equal(get('budget').value,'46');
  assert.match(get('sample').textContent,/held/);
}
console.log('Capture duration panel verified at 204 cutoff, schedule and reset combinations');
