'use strict';
const fs=require('node:fs'),vm=require('node:vm'),assert=require('node:assert/strict');
const read=p=>fs.readFileSync(p,'utf8');
const html=read('trace-reader.html');
const dom=new Map();
for(const [,id] of html.matchAll(/ id="(spHold\w+)"/g)){
  assert.ok(!dom.has(id));
  dom.set(id,{});
}
const el=id=>dom.get('spHold'+id);
for(const key of ['One','Two']){
  const options=html.split('id="spHold'+key+'">')[1].split('</select>')[0];
  assert.equal(options.match(/<option/g).length,8);
  el(key).value=options.match(/value="(\d)" selected/)[1];
}
const scripts=[...html.matchAll(/<script src="(examples\/split_stall[^"]+)"/g)].map(m=>read(m[1]));
assert.equal(scripts.length,2);
const data=vm.runInNewContext(scripts.join('\n')+'\nsplitStudy',{document:{getElementById:id=>dom.get(id)}});
const chart=()=>el('Grid').innerHTML+'\n',path='examples/split_stall.svg';
if(process.argv.includes('--write')) fs.writeFileSync(path,chart());
assert.equal(chart(),read(path));
assert.match(chart(),/Joint finish with two slots is 149 clocks/);
for(let k=0;k<64;k++){
  el('Grid').onclick({target:{closest:()=>({getAttribute:()=>String(k)})}});
  const i=1+Math.floor(k/8),j=1+k%8;
  assert.equal(+el('One').value,i);
  assert.equal(+el('Two').value,j);
  const svg=chart();
  assert.equal(svg.match(/data-cell=/g).length,64);
  assert.equal(svg.match(/stroke="#f4fbff"/g).length,1);
  assert.match(svg,new RegExp('data-cell="'+k+'"[^<]*<title>[^<]+</title><rect[^>]+stroke="#f4fbff"'));
  assert.ok(svg.includes(el('Comparison').textContent));
  for(const [m,x] of [681,806].entries()){
    const r=data.cases[m][k];
    const cells=[...svg.matchAll(new RegExp('<text x="'+x+'" y="(\\d+)"[^>]+>([^<]+)</text>','g'))]
      .filter(a=>+a[1]>100).map(a=>a[2]);
    assert.deepEqual(cells,[r.held.join(' · '),r.grants[5],r.accepted[5],r.deliveries[3],
      r.deliveries[7],r.peer,r.joint].map(String));
  }
  el('One').value=String(i);
  el('Two').value=String(j);
  el('Two').onchange();
  assert.equal(chart(),svg);
}
el('Example').onclick();
assert.equal(chart(),read(path));
console.log('64 placements, both designs, selectors, grid and reset verified');

// Two older panels used the same chart ID. Load both into the same
// document and ensure a selection can never replace its neighbour.
const ids=Array.from(html.matchAll(/ id="([^"]+)"/g),m=>m[1]);
assert.equal(new Set(ids).size,ids.length);
const nodes=new Map(ids.map(id=>[id,{}]));
for(const m of html.matchAll(/<select id="(ss\w+)">(.+?)<\/select>/g)){
  const opts=[...m[2].matchAll(/<option( selected)?>([^<]+)<\/option>/g)];
  nodes.get(m[1]).value=(opts.find(o=>o[1])||opts[0])[2];
}
const combined=[...html.matchAll(/<script src="(examples\/(?:sink_stall|search_service)[^"]+)"/g)].map(m=>read(m[1]));
assert.equal(combined.length,4);
vm.runInNewContext(combined.join('\n'),{document:{getElementById:id=>nodes.get(id)}});
assert.equal(nodes.get('ssHoldPlot').innerHTML+'\n',read('examples/sink_stall.svg'));
nodes.get('ssRead').value='2';
nodes.get('ssRead').onchange();
assert.equal(nodes.get('ssPlot').innerHTML+'\n',read('examples/service_search.svg'));
