'use strict';
const fs=require('node:fs'),vm=require('node:vm'),assert=require('node:assert/strict');
const read=f=>fs.readFileSync(f,'utf8'),html=read('trace-reader.html');
const ids=[...html.matchAll(/ id="(\w+)"/g)].map(m=>m[1]);
const dom=new Map(ids.map(id=>[id,{}]));
assert.equal(dom.size,ids.length);
const el=name=>dom.get('rs'+name);
const options=[...html.split('id="rsCase">')[1].split('</select>')[0].matchAll(/value="(\w+)"/g)].map(m=>m[1]);
el('Case').value=options[0];
const scripts=[...html.matchAll(/<script src="(examples\/read_state[^"]+)"/g)].map(m=>read(m[1]));
assert.equal(scripts.length,2);
const cases=vm.runInNewContext(scripts.join('\n')+'\nreadStateCases',{document:{getElementById:id=>dom.get(id)}});
assert.deepEqual(options.slice().sort(),Object.keys(cases).sort());
const chart=()=>el('Chart').innerHTML;
const svg='examples/read_state.svg';
if(process.argv.includes('--write'))fs.writeFileSync(svg,chart()+'\n');
assert.equal(read(svg),chart()+'\n');
assert.match(chart(),/99 slot-clocks over 64 distinct clocks.*tag 5.*-18.*tag 3.*-9.*First mismatch at 61/);
let total=0;
for(const name of options){
  const r=cases[name];
  el('Case').value=name;
  el('Case').onchange();
  assert.equal(+el('Edge').max,r.events.length-1);
  assert.equal(el('Jump').disabled,!r.alarm);
  assert.ok(el('CLI').textContent.endsWith(' '+name));
  let first=null;
  for(let t=0;t<r.events.length;t++){
    el('Edge').value=String(t);
    el('Edge').oninput();
    assert.doesNotMatch(chart(),/NaN|undefined|Infinity|width="-/);
    assert.ok(chart().includes('Before edge '+t+' '));
    assert.equal(el('State').textContent.includes('Descriptor takes'),r.bookings.some(row=>row[0]===t));
    if(chart().includes('Registers differ')&&first===null)first=t;
    total++;
  }
  assert.equal(first,r.alarm?r.alarm[0]:null);
  if(first!==null){
    el('Jump').onclick();
    assert.equal(+el('Edge').value,first);
  }
}
console.log(total,'read-state edges checked');
