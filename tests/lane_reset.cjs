'use strict';
const fs = require('node:fs'), vm = require('node:vm'), assert = require('node:assert/strict');
const read = p => fs.readFileSync(p,'utf8');
const html = read('return-lane.html');
const nodes = new Map([...html.matchAll(/ id="(\w+)"/g)].map(m=>[m[1],{}]));
const get = id => nodes.get(id);
get('resetAt').value = html.match(/<option value="(\d+)" selected>\d+<\/option>\s*<option value="17"/)[1];
get('releaseTime').value = html.match(/id="releaseTime" min="14" max="24" value="(\d+)"/)[1];
const scripts = [...html.matchAll(/<script src="(examples\/lane-reset[^"]*)"/g)].map(m=>read(m[1]));
assert.equal(scripts.length,2);
const traces = vm.runInNewContext(scripts.join('\n')+'\nlaneResets',{document:{getElementById:get}});
const plot = () => get('resetPlot').innerHTML;
const svg = 'examples/lane-reset.svg';
assert.match(plot(),/Offers differ at 17.*Transfers differ at 19/);
assert.match(get('releaseDetail').textContent,/17 · Reference holds P0. Injected model holds S0/);
if (process.argv.includes('--write')) fs.writeFileSync(svg,plot()+'\n');
assert.equal(read(svg),plot()+'\n');
for (const [reset,first,fire] of [[-1,null,null],[15,16,16],[16,17,19],[17,null,null]]) {
  get('resetAt').value=String(reset);
  get('resetAt').onchange();
  for (const [id,k] of [['jumpOwner',first],['jumpAck',fire]]) {
    assert.equal(get(id).disabled,k===null);
    const before=get('releaseTime').value;
    get(id).onclick();
    assert.equal(get('releaseTime').value,k??before);
  }
  for(let t=14;t<=24;t++) {
    get('releaseTime').value=String(t);
    get('releaseTime').oninput();
    const detail=get('releaseDetail').textContent;
    assert.ok(detail.startsWith('Clock '+t+' ·'));
    assert.ok(plot().includes('x="'+(149+(t-14)*68)+'" y="96"'));
    for (const [idx,job] of traces[reset].entries()) {
      const [kind,p,s,src,ok]=job.rows[t-14];
      const verb=src<0?(kind==='X'?'resets':'is idle'):
        (ok?'takes ':'holds ')+(src?'P'+p:'S'+s);
      assert.ok(detail.includes((idx?'Injected model ':'Reference ')+verb+'.'));
      assert.ok(plot().includes(job.dot+'  /  '+job.cycles+' clocks'));
    }
    assert.ok(!/undefined|NaN/.test(plot()));
  }
}
console.log('Reset replay passed 44 cursor positions, jump controls and SVG snapshot');
