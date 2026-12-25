'use strict';
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const html = fs.readFileSync('adversary.html','utf8');
const data = fs.readFileSync('examples/adversary-data.js','utf8');
const ui = Object.fromEntries(Array.from(html.matchAll(/ id="(\w+)"/g),m=>[m[1],{value:'0'}]));
ui.slider.value='3';
const env = {document:{getElementById:id=>ui[id]}};
vm.runInNewContext(data + html.split('<script>')[1].split('</script>')[0] +
    '\nthis.rows=samples; this.edge=edge; this.publish=publish; this.chart=chart;',env);
assert.match(ui.insight.textContent,/13 clocks.*15 clocks/);
assert.match(ui.details.innerHTML,/Tag 0 = free · Tag 1 = A1.*Issue \/ op B1/);
const [params,policies]=env.rows[0], [base,list]=policies[0];
const svg = env.chart(params,[base,list.at(-1)],3)+'\n';
if(process.argv.includes('--write')) fs.writeFileSync('examples/adversary.svg',svg);
else assert.equal(fs.readFileSync('examples/adversary.svg','utf8'),svg);
ui.miss.onclick();
assert.match(ui.plot.innerHTML,/Publish at 18/);
ui.worst.onclick();
assert.match(ui.plot.innerHTML,/Publish at 19/);
let traces=0;
for(const [i,[p,pol]] of env.rows.entries()){
  ui.fixture.value=String(i);
  ui.fixture.onchange();
  for(const [h,[greedy,witnesses]] of Object.entries(pol)){
    ui.policy.value=h;
    ui.policy.onchange();
    assert.equal(ui.miss.disabled,env.publish(greedy)===env.publish(witnesses.at(-1)));
    for(const [j,w] of witnesses.entries()){
      ui.finish.value=String(j);
      ui.finish.onchange();
      assert.ok(ui.plot.innerHTML.includes('Publish at '+env.publish(w)+'</text>'));
      assert.doesNotMatch(ui.plot.innerHTML,/undefined|NaN/);
    }
    for(const r of [greedy,...witnesses]){
      const slots=['free','free'];
      for(let t=0;t<=env.publish(r);t++){
        const d=env.edge(r,t,p[2],p[3]);
        assert.deepEqual(Array.from(d.tags),slots);
        if(t===p[2]||t===p[3]) assert.equal(d.issue,'X');
        const send=r[1].find(e=>e[0]===t), take=r[2].find(e=>e[0]===t);
        if(send){
          assert.equal(slots[send[1]],'free');
          slots[send[1]]='AB'[send[3]]+send[2];
          assert.equal(d.issue,slots[send[1]]);
        }
        if(take){
          assert.equal(d.grant,'1');
          assert.equal(d.reply,slots[take[1]]);
          assert.equal(d.stale,Number(d.reply[1])!==p.slice(2,4).filter(x=>t>x).length);
          slots[take[1]]='free';
        }
        if(t===env.publish(r)) assert.equal(d.issue,'V');
      }
      assert.deepEqual(slots,['free','free']);
      traces++;
    }
  }
}
console.log(traces,'verified trace displays across',env.rows.length,'reset scenarios');
