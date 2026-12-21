const fs = require('node:fs');
const vm = require('node:vm');
const assert = require('node:assert/strict');
const page = fs.readFileSync('recycle.html','utf8');
const fields = Object.fromEntries([...page.matchAll(/ id="(\w+)"/g)].map(m=>[m[1],{}]));
fields.scenario.selectedIndex = 0;
fields.cases.textContent = page.match(/application\/json">([^<]*)</)[1];
const cases = JSON.parse(fields.cases.textContent);
const context = vm.createContext({document:{getElementById:id=>fields[id]}});
vm.runInContext(page.split('<script>')[1].split('</script>')[0],context);
const csv = fs.readFileSync('examples/recycle.csv','utf8').trim().split('\n')
  .slice(1).map(row=>row.split(',')).filter(r=>r[1]!=='6');
let checked = 0;
for (const [index, study] of cases.entries()) {
  fields.scenario.selectedIndex = index;
  fields.scenario.onchange();
  assert.equal(fields.delta.textContent, ['60 saved','56 saved','4 extra'][index]);
  study.runs.forEach(({bus,starts},i)=>{
    const r = csv[2*index+i];
    assert.equal(bus.length, Number(r[9]));
    assert.equal(starts.length, study.origins.length);
    assert.equal(2*bus.replace(/[^DP]/g,'').length, Number(r[12]));
    assert.equal(2*bus.replace(/[^RDP]/g,'').length, Number(r[10]));
    assert.equal(2*bus.replace(/[^W]/g,'').length, Number(r[11]));
  });
  for (let t=0;t<study.origins.length-1;t++) {
    fields.tile.value = t;
    fields.tile.onchange();
    fields.prev.onclick();
    fields.next.onclick();
    fields.jump.onclick();
    assert.equal(fields.scrub.value,study.k+study.d-1);
    if(index===2) assert.match(fields.detail1.textContent,/Clock 13 · held prefetch/);
    for (let x=0;x<=fields.scrub.max;x++) {
      fields.scrub.value = x;
      fields.scrub.oninput();
      for (let i=0;i<2;i++) {
        const run=study.runs[i], clock=run.starts[t]+x;
        assert.ok(fields['detail'+i].textContent.startsWith('Clock '+clock+' · '));
        const bars=fields['bar'+i].innerHTML.match(/class="[^"]*"/g);
        assert.equal(bars.length,fields.scrub.max+1);
        assert.ok(bars[x].includes('selected'));
        checked++;
      }
      assert.equal(fields.prev.disabled,x===0);
      assert.equal(fields.next.disabled,x===fields.scrub.max);
    }
  }
}
console.log('Verified',checked,'aligned bus positions and byte totals');

fields.copies.textContent = page.match(/id="copies" type="application\/json">([^<]*)</)[1];
fields.job.value = 'long';
fields.rate.value = '2';
vm.runInContext(page.split('<script>')[2].split('</script>')[0],context);
const costs = fs.readFileSync('examples/copy.csv','utf8').trim().split('\n')
  .slice(1).map(r=>r.split(','));
const records = JSON.parse(fields.copies.textContent);
let slots = 0;
for (const job of ['long','short','held']) {
  fields.job.value = job;
  fields.job.onchange();
  for (const rate of ['1','2','3','4','8']) {
    fields.rate.value = rate;
    fields.rate.onchange();
    const group = records[job][rate];
    const expected = costs.filter(r=>r[0]===job && r[1]===rate);
    assert.equal(expected.length,4);
    for(let t=fields.tick.min;t<=fields.tick.max;t++){
      fields.tick.value=t;
      fields.tick.oninput();
      assert.equal(fields.time.textContent,'Clock '+t);
      const lines=fields.policies.innerHTML.split('<div class="track">').slice(1);
      assert.equal(lines.length,4);
      lines.forEach((line,i)=>{
        const row=group[i];
        assert.equal(row.cycles,Number(expected[i][3]));
        assert.equal(row.tail,Number(expected[i][7]));
        assert.ok(line.includes(row.cycles+' clocks'));
        const [phase, action, offset, hex]=row.cells[t-row.start];
        assert.ok(line.includes('<code>'+phase+' · '));
        if(action) {
          const label=action==='copy'?'Stage':action==='held'?'Pending':'Port';
          assert.ok(line.includes(label+' → B['+offset+'] · '+hex.match(/../g).join(' ')));
        }
        assert.equal((line.match(/ selected/g)||[]).length,1);
        slots++;
      });
    }
  }
}
assert.equal(slots,960);
console.log('Checked',slots,'input slot positions for 60 copy schedules');
