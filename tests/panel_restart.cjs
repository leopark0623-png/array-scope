// Execute the offline page against a small DOM substitute.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const html = fs.readFileSync('panel-restart.html', 'utf8');
const nodes = Object.fromEntries(Array.from(html.matchAll(/\bid="([\w-]+)"/g), m => [m[1], {}]));
nodes.records.textContent = html.split('id="records">')[1].split('</script>')[0];
const records = JSON.parse(nodes.records.textContent);
nodes.width.value = '2';
nodes.edge.value = '17';
vm.runInNewContext(html.split('<script>')[1].split('</script>')[0],
                   {document: {getElementById: name => nodes[name]}});
assert.equal(records.length, 59);
const fields = ['a','b','lost','reads','accepted','grant','advance','commit','shared','immediate'];
for (const r of records) {
  nodes.width.value = String(r.width);
  nodes.width.onchange();
  nodes.edge.value = String(r.reset);
  nodes.edge.oninput();
  const data = records.filter(d => d.width === r.width);
  assert.equal(nodes.clock.textContent, r.reset+' / '+data.length);
  const pair = data.slice(Math.max(0,r.reset-2),Math.max(2,r.reset));
  assert.deepEqual([nodes.left.textContent,nodes.right.textContent],pair.map(d => d.reset));
  const cells = Array.from(nodes.rows.innerHTML.matchAll(/<td>(\d+)<\/td>/g), m => +m[1]);
  assert.deepEqual(cells,fields.flatMap(k => pair.map(d => d[k])));
  assert.equal(nodes.plot.innerHTML.match(/<circle /g).length,data.length);
  assert(nodes.plot.innerHTML.includes('r="6" fill="#007566"><title>Reset '+r.reset+', commit '+r.commit));
  assert(!/NaN|undefined/.test(nodes.plot.innerHTML));
  for (const d of pair) {
    assert(nodes.explain.textContent.includes('clock '+(d.reset+1)+', read READY is '+(d.retry.startsWith('RD')?'high':'low')));
  }
}
nodes.restore.onclick();
assert.equal(nodes.finding.textContent,'Reset 16 → 17 · 2 extra bytes discarded · 12 clocks earlier');
nodes.width.value = '4';
nodes.width.onchange();
assert.equal(nodes.right.textContent,13);
console.log('Mock DOM verified 59 panel records, width changes and restore');
