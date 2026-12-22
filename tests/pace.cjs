const fs = require('node:fs'), vm = require('node:vm'), assert = require('node:assert/strict');
const page = fs.readFileSync('pace.html','utf8');
const ui = {}, buttons = [];
function element() {
  return {
    setAttribute(k,v) { this[k]=v; },
    appendChild(child) {
      if (child.id) ui[child.id]=child;
      else buttons.push(child);
    }
  };
}
for (const [,id] of page.matchAll(/ id="(\w+)"/g)) ui[id]=element();
ui.records.textContent=page.split('id="records">')[1].split('</script>')[0];
ui.count.value='9';
vm.runInNewContext(page.split('<script>')[1].split('</script>')[0],
  {document:{getElementById:id=>ui[id],createElement:element}});
assert.equal(buttons.length,13);
for (const [id,headline] of [['clean','9 to 5'],['gap','6 to 5'],['tie','Both policies'],['drain','11 to 3']]) {
  ui[id].onclick();
  assert.equal(ui[id]['aria-pressed'],'true');
  assert.ok(ui.title.textContent.includes(headline));
}
const rows=JSON.parse(ui.records.textContent);
assert.deepEqual(rows.map(r=>r.join(',')),
  fs.readFileSync('examples/pace.csv','utf8').trim().split('\n').slice(1));
assert.equal(new Set(rows.map(r=>r.slice(0,3).join())).size,736);
let better=0, optimal=0, paths=0;
for(const [n,a,b,served,cycles,s,w,d,t,k,z,v,e,u,h,best,low,total] of rows){
  ui.count.value=String(n);
  ui.count.onchange();
  for(const button of buttons) if(button['aria-pressed']==='true') button.onclick();
  for(const edge of [b,a]) if(edge) buttons[edge-19].onclick();
  assert.equal(ui.badge.textContent,(b?2:a?1:0)+' / 2');
  assert.equal(buttons.filter(el=>el.disabled).length,b?11:0);
  assert.ok(ui.detail.textContent.includes(cycles+' clocks and serve '+served+' original'));
  const panels=ui.matrix.innerHTML.split('<div class="row">').slice(2);
  assert.equal(panels.length,3);
  for(const [i,path] of [s,z,best].entries()){
    const cells=Array.from(panels[i].matchAll(/class="cell ([^"]*)">([^<]+)/g));
    assert.equal(cells.length,15);
    assert.equal(cells.slice(0,path.length).map(m=>m[2]).join(''),path);
    assert.equal(path.split('R').length-1,served);
    assert.ok(panels[i].includes('<span class="stat">'+[w,v,low][i]+'</span>'));
    if(i===2) continue;
    const [due,end,kind]=i?[e,u,h]:[d,t,k];
    assert.equal(cells.filter(m=>m[1].includes('wait')).length,end-due);
    assert.equal(end-due,i?v:w);
    assert.equal(cells[end-19][1],'R end');
    const message=kind==='drop'?'discarded after cancellation':'accepted';
    assert.ok(ui.witness.innerHTML.includes('Due at '+due+', '+message+' at '+end));
  }
  assert.ok(w>=v && v>=low);
  better+=Number(v<w);
  optimal+=Number(v===low);
  paths+=total;
}
assert.deepEqual([better,optimal,paths],[273,557,22184]);
console.log('Checked 736 latency comparisons, 2,208 timelines and four presets.');
