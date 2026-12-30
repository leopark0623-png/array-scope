// Headless logic checks only. The minimal DOM does not test CSS or layout.
const fs=require('node:fs'), vm=require('node:vm'), assert=require('node:assert/strict');
const html=fs.readFileSync('latency-order.html','utf8');
function element(){
  return {style:{},children:[],setAttribute(k,v){this[k]=v},
          appendChild(c){this.children.push(c)},replaceChildren(){this.children=[]}};
}
const ui=Object.fromEntries([...html.matchAll(/\bid="(\w+)"/g)].map(m=>[m[1],element()]));
ui.records.textContent=html.split('id="records">')[1].split('</script>')[0];
ui.observations.textContent=html.split('id="observations">')[1].split('</script>')[0];
ui.damage.value='4';
ui.scheme.value='1';
ui.delay.value='56';
ui.pos.value='35';
ui.width.value='6';
const data=JSON.parse(ui.records.textContent);
ui.mode.value='raw';
ui.phase.value='17';
vm.runInNewContext(html.split('<script>')[1].split('</script>')[0],
    {document:{getElementById:k=>ui[k],createElement:element}});
assert.equal(ui.finding.textContent,'36 earlier');
ui.loss.onclick();
assert.equal(ui.finding.textContent,'72 later');
ui.control.onclick();
assert.equal(ui.finding.textContent,'Same clock');
ui.win.onclick();
assert.match(ui.detail.textContent,/returns first/);
let checked=0;
for(const mode of ['raw','padded','base','peak']){
  ui.mode.value=mode;
  ui.mode.onchange();
  const fixed=['base','peak'].includes(mode);
  assert.equal(ui.phase.disabled,fixed);
  (fixed?[data[mode]]:data[mode]).forEach(({rows,commit},p)=>{
    ui.phase.value=String(p);
    ui.phase.oninput();
    assert.deepEqual([ui.direct.textContent,ui.registered.textContent],commit);
    assert.equal(ui.bars.children.length,15);
    const first=rows.findIndex(r=>r[4]<r[2]);
    assert.equal(ui.jump.disabled,first<0);
    if(first>=0){
      ui.jump.onclick();
      assert.equal(ui.bars.children[first]['aria-pressed'],'true');
    }
    rows.forEach(([tile,a,b,c,d],i)=>{
      ui.bars.children[i].onclick();
      assert.equal(ui.selected.textContent,'Grant '+(i+1)+' · tile '+tile);
      assert.equal(ui.bars.children.filter(e=>e['aria-pressed']==='true').length,1);
      assert.deepEqual([...ui.rows.innerHTML.matchAll(/<td>(\d+)<\/td>/g)].map(m=>+m[1]),
                       [a,a%64,b-a,b,c,c%64,d-c,d]);
      assert.doesNotMatch(ui.bars.children[i].innerHTML,/undefined|NaN/);
      checked++;
    });
  });
}
assert.equal(checked,1950);
console.log('Mock DOM checked',checked,'grant selections');
const series=JSON.parse(ui.observations.textContent);
const symbols='0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz-_';
assert.equal(series.length,2560);
ui.alias.onclick();
assert.match(ui.answer.textContent,/Ambiguous · #3, #4$/);
assert.match(ui.budget.textContent,/150 bits per pair · 8 of /);
const readings=()=>ui.samples.children.map(c=>c.innerHTML);
const first=readings();
ui.partner.onclick();
assert.equal(+ui.pos.value,59);
assert.deepEqual(readings(),first);
ui.sparse.onclick();
assert.equal(ui.partner.disabled,true);
assert.match(ui.answer.textContent,/#4$/);
assert.match(ui.budget.textContent,/60 bits per pair · 0 of /);
series.forEach((s,n)=>{
  ui.pos.value=n%64;
  ui.delay.value=25+Math.floor(n/64);
  ui.pos.oninput();
  const label=symbols.indexOf(s[30]);
  assert.equal(ui.answer.textContent,'First earlier response · '+(label?'#'+label:'none'));
  ui.samples.children.forEach((button,j)=>{
    const keep=[1,2,5,7,14].includes(j+1);
    assert.equal(button['aria-pressed'],String(keep));
    assert.equal(button.innerHTML.split('<br>').slice(1).join(','),
      keep?[symbols.indexOf(s[j]),symbols.indexOf(s[15+j])].join(','):'–,–');
  });
});
ui.every.onclick();
assert.match(ui.budget.textContent,/180 bits per pair · 0 of /);
ui.samples.children[0].onclick();
assert.match(ui.budget.textContent,/168 bits per pair · 64 of /);
for(const b of ui.samples.children.slice(1))b.onclick();
assert.match(ui.budget.textContent,/^0 bits per pair · 2560 of /);
ui.width.value='1';
ui.width.onchange();
assert.match(ui.explain.textContent,/every 2 clocks/);
console.log('Checked 2560 sparse diagnoses, 38400 displayed columns and ambiguous controls');

assert.match(ui.verdict.textContent,/Missed fault · accepted #5/);
const outcomes=['none','#1','#1','#8','#5','#6','#8','none','#8'];
const original=['none','none','#2','none','none','#7','none','#8','none'];
for(let n=0;n<=8;n++){
  ui.damage.value=String(n);
  ui.damage.onchange();
  for(let mode=0;mode<3;mode++){
    ui.scheme.value=String(mode);
    ui.scheme.onchange();
    assert.equal(ui.strip.children.length,15);
    assert.equal(ui.comparison.textContent,
        'First earlier response · truth '+original[n]+' · unguarded lookup '+outcomes[n]);
    const caught=n===8?mode!==2:n>0&&(mode===2||n%(mode===1?4:2)!==0);
    assert.equal(ui.verdict.textContent.startsWith('Rejected'),caught);
    assert.equal(ui.strip.children.some(x=>x.class==='miss'),caught);
    assert.equal(ui.verdict.textContent.startsWith('Missed fault'),n>0&&!caught);
  }
}
console.log('Checked 27 combinations of replay, clean control, swap and tag pattern');
