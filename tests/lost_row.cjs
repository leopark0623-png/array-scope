'use strict';
const fs=require('node:fs'),vm=require('node:vm'),assert=require('node:assert/strict');
const read=p=>fs.readFileSync(p,'utf8'),html=read('lost-row.html');
const nodes=new Map([...html.matchAll(/ id="(\w+)"/g)].map(m=>[m[1],{}]));
const get=id=>nodes.get(id);
get('lost').value='5';
const scripts=[...html.matchAll(/<script src="(examples\/lost[^"]*)"/g)].map(m=>read(m[1]));
assert.equal(scripts.length,2);
vm.runInNewContext(scripts.join('\n'),{document:{getElementById:get}});
const file='examples/lost.svg',plot=()=>get('chart').innerHTML;
if(process.argv.includes('--write')) fs.writeFileSync(file,plot()+'\n');
assert.equal(read(file),plot()+'\n');
for (const [n,unique] of [1457,908,969,847,908,725,908,1457].entries()) {
  get('lost').value=String(n);
  get('lost').onchange();
  assert.ok(get('summary').textContent.includes('): '+unique+' unique,'));
  assert.match(get('summary').textContent,/Seven jobs .*1457 unique, 0 ambiguous, 0 hidden/);
  const cards=get('cards').innerHTML.split('</article>');
  assert.match(cards[1],/<strong>M1<\/strong>/);
  assert.equal(cards[0].includes('M1, D7'),n===5);
  assert.equal((cards[0].match(/-/g)||[]).length,n>0 && n<7 ? 3 : 0);
}
get('reset').onclick();
assert.equal(read(file),plot()+'\n');
console.log('All loss controls, default replay and diagram passed');
