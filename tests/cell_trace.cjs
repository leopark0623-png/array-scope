'use strict';
const fs=require('node:fs'),vm=require('node:vm'),assert=require('node:assert/strict');
const read=f=>fs.readFileSync(f,'utf8'),html=read('trace-reader.html');
const ids=[...html.matchAll(/ id="(\w+)"/g)].map(m=>m[1]);
const dom=new Map(ids.map(id=>[id,{}]));
assert.equal(dom.size,ids.length);
const el=id=>dom.get('cell'+id);
el('Pace').value='';el('Mode').value='both';el('Index').value='3';el('Time').value='118';el('Ring').value='2';
const scripts=[...html.matchAll(/<script src="(examples\/cell_trace[^"]+)"/g)].map(m=>read(m[1]));
assert.equal(scripts.length,2);
const data=vm.runInNewContext(scripts.join('\n')+'\ncellTrace',{document:{getElementById:id=>dom.get(id)}});
const svg='examples/cell_trace.svg';
if(process.argv.includes('--write'))fs.writeFileSync(svg,el('Chart').innerHTML+'\n');
assert.equal(read(svg),el('Chart').innerHTML+'\n');
assert.match(read(svg),/Published 687.*Expected -81/);
assert.match(el('Reason').textContent,/768/);
let count=0;
for(const pace of ['', 'p'])for(const ring of [2,8])for(const mode of ['clean','gap','lane','both']){
  const shift=ring===2?16:0, wrong=mode==='lane'||mode==='both',gap=mode==='gap'||mode==='both';
  const pe=(pace?99:73)+shift, pub=(pace?138:91)+shift, end=Math.max(118,pub);
  el('Pace').value=pace;el('Pace').onchange();
  el('Mode').value=mode;el('Mode').onchange();
  el('Ring').value=String(ring);el('Ring').onchange();
  assert.equal(el('First').disabled,mode==='clean');
  if(mode!=='clean'){
    el('First').onclick();
    assert.equal(+el('Time').value,Math.min(wrong?pe:Infinity,gap?113:Infinity));
  }
  el('Publish').onclick();
  assert.equal(+el('Time').value,pub);
  el('End').onclick();
  assert.equal(+el('Time').value,end);
  for(let cell=0;cell<6;cell++){
    el('Index').value=String(cell);el('Index').onchange();
    for(let t=0;t<=end;t++){
      el('Time').value=String(t);el('Time').oninput();
      const plot=el('Chart').innerHTML;
      assert.doesNotMatch(plot,/undefined|NaN|Infinity/);
      assert.ok(plot.includes('>'+(t<pub?'pending':wrong?'wrong':'correct').toUpperCase()+'</text>'));
      assert.ok(plot.includes('>'+(gap&&t>=113?'mismatch':t<118?'pending':'complete').toUpperCase()+'</text>'));
      assert.equal(plot.includes('First PE difference'),wrong&&t>=pe);
      assert.equal(el('Record').textContent.includes('shows idle'),gap&&t>=113);
      assert.equal(el('Rows').innerHTML.includes('>768<'),wrong&&cell===3&&t>=pe);
      const steps=data[ring+pace].paths[Number(wrong)][cell].filter(e=>e[0]<=t);
      assert.equal((el('Rows').innerHTML.match(/<tr/g)||[]).length,Math.max(steps.length,1));
      assert.ok(el('CLI').textContent.endsWith('--cell '+cell+' --fault '+mode+' --through '+t));
      count++;
    }
  }
}
console.log(count,'physical clock, storage, fault and output selections verified');
