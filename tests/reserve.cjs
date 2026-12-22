const fs = require('node:fs'), vm = require('node:vm'), assert = require('node:assert/strict');
const page = fs.readFileSync('reserve.html','utf8');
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
ui.period.value='4';
ui.count.value='3';
vm.runInNewContext(page.split('<script>')[1].split('</script>')[0],
  {document:{getElementById:id=>ui[id],createElement:element}});
assert.equal(buttons.length,13);
assert.match(ui.title.textContent,/avoidable/);
ui.block.onclick();
assert.match(ui.title.textContent,/No feasible/);
ui.cost.onclick();
assert.match(ui.detail.textContent,/2 original transfers.*maximum is 4/);
ui.save.onclick();
assert.equal(ui.save['aria-pressed'],'true');
const rows=JSON.parse(ui.records.textContent);
assert.deepEqual(rows.map(r=>r.join(',')),
  fs.readFileSync('examples/reserve.csv','utf8').trim().split('\n').slice(1));
assert.equal(new Set(rows.map(r=>r.slice(0,4).join())).size,828);
const admitted=[0,0,0,0,0], reads=[0,0,0,0,0];
let matched=0;
for (const [p,n,a,b,best,batch,slack,one,two] of rows) {
  ui.period.value=String(p);
  ui.period.onchange();
  ui.count.value=String(n);
  ui.count.onchange();
  for (const button of buttons) if (button['aria-pressed']==='true') button.onclick();
  for (const edge of [b,a]) if (edge) buttons[edge-19].onclick();
  assert.equal(ui.badge.textContent,(b?2:a?1:0)+' / 2');
  for (const [j,button] of buttons.entries()) {
    const active=[a,b].includes(19+j);
    assert.equal(button['aria-pressed'],String(active));
    assert.equal(!!button.disabled,!!b&&!active);
  }
  const panels=ui.matrix.innerHTML.split('<div class="row">').slice(2);
  assert.equal(panels.length,5);
  for (const [i,s] of [batch,slack,one,two,best].entries()) {
    if (!s) {
      assert.ok(panels[i].includes(best?'Deadline missed':'Insufficient service'));
      continue;
    }
    const trace=Array.from(panels[i].matchAll(/class="cell [^"]*">([^<]+)/g),m=>m[1]).join('');
    assert.equal(trace,s.padEnd(13,'·'));
    assert.match(s,/^[CcRrX]*F$/);
    const count=s.split('R').length-1;
    assert.ok(panels[i].includes('<span class="stat">'+count+'</span>'));
    admitted[i]++;
    reads[i]+=count;
  }
  assert.equal(!!two,!!best);
  if (best && two.split('R').length===best.split('R').length) matched++;
}
assert.deepEqual(admitted,[621,466,482,621,621]);
assert.deepEqual(reads,[0,533,466,530,660]);
assert.equal(matched,504);
console.log('Checked 828 reset selections, five timelines per input and three presets.');
