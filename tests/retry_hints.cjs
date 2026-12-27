'use strict';
const fs=require('node:fs'),vm=require('node:vm'),assert=require('node:assert/strict');
const read=p=>fs.readFileSync(p,'utf8');
const page=read('retry-hints.html');
const ids=[...page.matchAll(/ id="(\w+)"/g)].map(m=>m[1]);
const dom=new Map(ids.map(id=>[id,{dataset:{}}]));
assert.equal(dom.size,ids.length);
const el=id=>dom.get(id);
el('profile').value='short';
el('width').value='3';
el('bits').querySelector=()=>({focus(){}});
const scripts=[...page.matchAll(/<script src="([^"]+)"/g)].map(m=>read(m[1]));
const data=vm.runInNewContext(scripts.join('\n')+'\nretryHints',{document:{getElementById:el}});
const svg='examples/retry_hints.svg';
if(process.argv.includes('--write'))fs.writeFileSync(svg,el('bars').innerHTML+'\n');
assert.equal(read(svg),el('bars').innerHTML+'\n');
assert.match(el('saving').textContent,/46.1%.*468 of 528/);
assert.match(el('verdict').textContent,/False timeout at 33/);
el('width').value='5';
el('width').onchange();
assert.match(el('verdict').textContent,/on time.*73/);
assert.match(el('why').textContent,/falls back/);
for(const [name,count] of Object.entries({short:528,busy:880,queued:226,fixed:576})){
  el('profile').value=name;
  el('profile').onchange();
  const d=data[name];
  assert.equal(d.count,count);
  assert.equal(d.frequencies.reduce((s,a)=>s+a[1],0),count);
  for(const r of d.stats)assert.ok(el('bars').innerHTML.includes((r.total/count).toFixed(2)));
}
for(const width of [3,5]){
  el('width').value=String(width);
  el('width').onchange();
  for(let x=0;x<1<<width;x++){
    el('none').onclick();
    for(let b=0;b<width;b++)if(x&(1<<b))el('bits').onclick({target:{dataset:{index:String(b)}}});
    const r=data.replay.rows[width][x];
    assert.equal(el('verdict').dataset.fail,String(r.deadline<41));
    assert.equal(el('why').textContent.includes('falls back'),r.fallbacks===1);
    assert.equal((el('bits').innerHTML.match(/aria-pressed="true"/g)||[]).length,x.toString(2).split('1').length-1);
    assert.ok(el('command').textContent.endsWith('--width '+width+' --xor '+x));
  }
  el('two').onclick();
  assert.equal(el('verdict').dataset.fail,String(width===3));
}
console.log('Four traffic profiles and all 40 reset symbol changes verified');
