// Headless logic checks only. The minimal DOM does not test CSS or layout.
const fs=require('node:fs'), vm=require('node:vm'), assert=require('node:assert/strict');
const html=fs.readFileSync('latency-order.html','utf8');
function element(){
  return {style:{},children:[],setAttribute(k,v){this[k]=v},
          appendChild(c){this.children.push(c)},replaceChildren(){this.children=[]}};
}
const ui=Object.fromEntries([...html.matchAll(/\bid="(\w+)"/g)].map(m=>[m[1],element()]));
ui.records.textContent=html.split('id="records">')[1].split('</script>')[0];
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
