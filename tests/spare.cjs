'use strict';
const fs=require('node:fs'),vm=require('node:vm'),assert=require('node:assert/strict');
const read=f=>fs.readFileSync(f,'utf8'),html=read('trace-reader.html');
const ids=[...html.matchAll(/ id="(\w+)"/g)].map(m=>m[1]);
const dom=new Map(ids.map(id=>[id,{}]));
assert.equal(dom.size,ids.length);
const el=name=>dom.get('sp'+name);
const scripts=[...html.matchAll(/<script src="(examples\/spare[^"]+)"/g)].map(m=>read(m[1]));
assert.equal(scripts.length,2);
const data=vm.runInNewContext(scripts.join('\n')+'\nspareData',{document:{getElementById:id=>dom.get(id)}});
const svg='examples/spare.svg';
if(process.argv.includes('--write'))fs.writeFileSync(svg,el('Chart').innerHTML+'\n');
assert.equal(read(svg),el('Chart').innerHTML+'\n');
assert.match(read(svg),/12 clocks faster.*>76<.*>66<.*>76<.*>64</);
assert.match(el('Stats').textContent,/121 faster, 245 tied, 0 slower.*35018 → 33744.*242 → 0/);
el('Loss').onclick();
assert.match(el('Chart').innerHTML,/6 clocks slower.*>172<.*>178</);
assert.match(el('Why').textContent,/12 → 10/);
assert.match(el('Stats').textContent,/7 slower/);
let total=0;
for(const [g,length] of [366,105,105,315].entries()){
  el('Group').value=String(g);el('Group').onchange();
  assert.equal(+el('Row').max,length);
  assert.equal(data.groups[g].length,length);
  for(const [index,[i,j,old,next,a,b,c,d]] of data.groups[g].entries()){
    el('Row').value=String(index+1);el('Row').oninput();
    const plot=el('Chart').innerHTML;
    assert.doesNotMatch(plot,/undefined|NaN|Infinity/);
    assert.equal(el('Number').textContent,(index+1)+' / '+length);
    assert.ok(el('CLI').textContent.endsWith([i,j,old,next].join(' ')));
    assert.ok(plot.includes('Mask '+data.masks[i]));
    const cells=[...plot.matchAll(/>(\d+)<\/text>/g)].map(m=>+m[1]);
    assert.deepEqual(cells,[...a,...b,...d,...c]);
    const delta=c[0]-a[0];
    assert.ok(plot.includes(delta===0?'Equal time':Math.abs(delta)+' clocks '+(delta<0?'faster':'slower')));
    total++;
  }
}
el('Win').onclick();
assert.equal(el('Chart').innerHTML+'\n',read(svg));
console.log(total,'schedule comparisons checked');
