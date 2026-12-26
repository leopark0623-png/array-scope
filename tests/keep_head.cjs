'use strict';
const fs = require('node:fs'), vm = require('node:vm'), assert = require('node:assert/strict');
const read = name=>fs.readFileSync(name,'utf8');
const html = read('trace-reader.html');
const nodes = new Map([...html.matchAll(/ id="(keep\w+)"/g)].map(m=>[m[1],{}]));
const get = key=>nodes.get('keep'+key);
const cases = [...html.split('id="keepCase">')[1].split('</select>')[0].matchAll(/value="(\w+)"/g)].map(m=>m[1]);
get('Case').value=cases[0];
const scripts = [...html.matchAll(/<script src="(examples\/keep_head[^"]*)"/g)].map(m=>read(m[1]));
assert.equal(scripts.length,2);
const data=vm.runInNewContext(scripts.join('\n')+'\nkeepHeadStudy',{document:{getElementById:id=>nodes.get(id)}});
assert.deepEqual(cases,Object.keys(data.cases));
const plot=()=>get('Chart').innerHTML, file='examples/keep_head.svg';
assert.match(get('Edge').textContent,/55 · reset · ready/);
assert.match(get('Rows').innerHTML,/01 accepted/);
if (process.argv.includes('--write')) fs.writeFileSync(file,plot()+'\n');
assert.equal(read(file),plot()+'\n');
let count=0;
for (const name of cases) {
  const sample=data.cases[name];
  get('Case').value=name;
  get('Case').onchange();
  const slider=get('Time');
  assert.equal(+slider.value,sample.resets[0]);
  assert.equal(+slider.max,Math.max(...sample.runs.map(r=>r.joint))-1);
  const seen=[[],[]];
  for (let t=0;t<=+slider.max;t++) {
    slider.value=String(t);
    slider.oninput();
    assert.doesNotMatch(plot(),/NaN|undefined|Infinity/);
    assert.equal(get('Edge').textContent.includes('reset'),sample.resets.includes(t));
    const cells=[...get('Rows').innerHTML.matchAll(/<td>([^<]*)<\/td>/g)].map(m=>m[1]);
    assert.equal(cells.length,8);
    for (const i of [0,1]) {
      const r=sample.runs[i];
      const [offer,issue,n,done]=cells.slice(i*4,i*4+4);
      if (offer.endsWith('accepted')) {
        assert.equal((t+1)%sample.period,0);
        seen[i].push(offer.slice(0,2));
      }
      assert.equal(+n,seen[i].length);
      assert.equal(+done,r.delivered.filter(k=>k<=t).length);
      const request=r.issues.find(a=>a[0]===t);
      assert.equal(issue,request?'word '+request[1]+' / ID '+request[2]:'—');
    }
    count++;
  }
  for (const i of [0,1]) assert.equal(seen[i].join(' '),sample.runs[i].raw);
  assert.equal(seen[1].length,16);
  for (const key of ['Back','Next']) {
    while (!get(key).disabled) {
      const t=+slider.value;
      get(key).onclick();
      assert.ok(key==='Back'?+slider.value<t:+slider.value>t);
    }
  }
}
console.log('Verified both byte streams, event navigation and '+count+' clock selections');
