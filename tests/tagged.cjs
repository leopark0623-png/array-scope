'use strict';
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const html = fs.readFileSync('tagged.html', 'utf8');
const elements = new Map([...html.matchAll(/ id="(\w+)"/g)].map(m => [m[1], {}]));
const get = id => elements.get(id);
const data = html.match(/application\/json">(.+?)<\/script>/)[1];
get('data').textContent = data;
for (const id of ['period', 'edge', 'delay']) {
  const options = html.split('id="' + id + '">')[1].split('</select>')[0];
  get(id).value = options.match(/<option selected>(\d+)/)?.[1] ??
    options.match(/<option value="(\d+)"/)[1];
}
vm.runInNewContext(html.split('<script>')[1].split('</script>')[0],
                   {document: {getElementById: get}});
const summary = () => get('summary').textContent;
assert.equal(summary(), 'Two tags finish 8 clocks later');
get('fast').onclick();
assert.equal(summary(), 'Two tags finish 4 clocks sooner');
get('reverse').onclick();
const table = get('two').innerHTML;
assert.ok(table.includes('N, depth'));
const installed = [...table.matchAll(/class="install".*?<td>New<\/td><td>(.*?)<\/td>/g)];
assert.deepEqual(installed.map(m => m[1]), ['N, depth', 'M, K']);
get('slow').onclick();
assert.equal(summary(), 'Two tags finish 8 clocks later');
const cases = JSON.parse(data);
assert.equal(Object.keys(cases).length, 144);
for (const [key, pair] of Object.entries(cases)) {
  const [p, f, x, d] = key.split('-');
  get('period').value = p;
  get('period').onchange();
  assert.equal(get('phase').innerHTML.match(/<option>/g).length, Number(p));
  for (const [id, value] of [['phase', f], ['edge', x], ['delay', d]]) {
    get(id).value = value;
    get(id).onchange();
  }
  const delta = pair[0][0] - pair[1][0];
  assert.ok(summary().endsWith(delta > 0 ? 'sooner' : delta < 0 ? 'later' : 'together'));
  pair.forEach(([span, bytes, stale, events], i) => {
    const card = get(i ? 'two' : 'one').innerHTML;
    assert.ok(card.includes('· ' + span + ' clocks after reset'));
    assert.ok(card.includes(bytes + ' B requested · ' + stale + ' discarded'));
    assert.deepEqual([...card.matchAll(/<tr class="(\w+)"><td>(\d+)<\/td>/g)]
      .map(m => [Number(m[2]), m[1]]), events.map(e => e.slice(0, 2)));
    assert.deepEqual(events.at(-1), [Number(x) + span, 'publish']);
  });
}
console.log('Checked three presets and 144 paired captures in Node');
