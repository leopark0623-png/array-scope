'use strict';
const fs = require('node:fs'), vm = require('node:vm'), assert = require('node:assert/strict');
const read = name => fs.readFileSync(name,'utf8');
const html = read('trace-reader.html');
const nodes = new Map();
for (const [,id,rest] of html.matchAll(/ id="(link\w+)"([^>]*)>/g)) {
  assert.ok(!nodes.has(id));
  const options = [...html.split('id="'+id+'">')[1]?.split('</select>')[0]?.matchAll(/<option>(\d+)<\/option>/g)??[]].map(x=>x[1]);
  const value = rest.match(/value="(\d+)"/)?.[1] ?? options[0];
  nodes.set(id,{value,options,setAttribute(k,v){this[k]=v;}});
}
const get = id=>nodes.get('link'+id);
const scripts = [...html.matchAll(/<script src="(examples\/trace_link[^"]*)"/g)].map(m=>read(m[1]));
assert.equal(scripts.length,2);
const data = vm.runInNewContext(scripts.join('\n')+'\ntraceLink',{document:{getElementById:id=>nodes.get(id)}});
const file='examples/trace_link.svg', plot=()=>get('Chart').innerHTML;
assert.match(plot(),/Edge 87.*21 clocks sooner/);
if (process.argv.includes('--write')) fs.writeFileSync(file,plot()+'\n');
assert.equal(read(file),plot()+'\n');
assert.match(html,/id="linkTime" min="0" max="101"/);
const results = [[0,0,0],[0,0,0]];
let count=0;
for (const s of data.studies) {
  for (const name of ['Words','First','Period']) {
    const c = get(name);
    c.value = String(s[name.toLowerCase()]);
    assert.ok(c.options.includes(c.value));
    c.oninput();
  }
  for (let i=0;i<=101;i++) {
    const edge=i?i+11:-1;
    get('Time').value=String(i);
    get('Time').oninput();
    assert.equal(get('Time')['aria-valuetext'],i?'at edge '+edge:'off');
    assert.equal(get('Command').textContent,'python3 -B examples/trace_link.py --case '+
      [s.words,s.first,s.period,edge].join(' '));
    const row = s.rows[i];
    const cells = [...get('Rows').innerHTML.matchAll(/<td>(\d+)<\/td>/g)].map(m=>Number(m[1]));
    assert.deepEqual(cells,Array.from(row.flat()));
    assert.doesNotMatch(plot(),/NaN|undefined|Infinity/);
    const bars=[...plot().matchAll(/width="5.7" height="([\d.]+)" fill="(#[\da-f]+)"/g)];
    assert.equal(bars.length,101);
    if (i) {
      const diff = row[2][0]-row[0][0];
      assert.equal(bars[i-1][2],diff<0?'#00776c':'#ae4e26');
      assert.equal(Number(bars[i-1][1])===0,diff===0);
    }
    for (const k of [1,2]) results[k-1][1+Math.sign(row[k][0]-row[0][0])]++;
    count++;
  }
}
assert.equal(count,1224);
assert.deepEqual(results,[[3,149,1072],[1,57,1166]]);
get('Partial').onclick();
assert.match(get('Note').textContent,/discards 3 of 4/);
get('Win').onclick();
assert.equal(read(file),plot()+'\n');
console.log('Verified 1,224 link comparisons, both presets and exported SVG');
