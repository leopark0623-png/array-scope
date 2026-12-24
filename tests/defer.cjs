'use strict';
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const source = fs.readFileSync('defer.html', 'utf8');
const elements = new Map([...source.matchAll(/ id="(\w+)"/g)].map(m => [m[1], {}]));
const get = id => elements.get(id);
const data = source.match(/application\/json">(.+?)<\/script>/)[1];
get('data').textContent = data;
vm.runInNewContext(source.split('<script>')[1].split('</script>')[0],
                   {document: {getElementById: get}});
const summary = () => get('summary').textContent;
assert.match(summary(), /4 clocks later/);
get('single').onclick();
assert.match(summary(), /5 clocks sooner/);
assert.equal(get('edge').value, '6');
const cases = JSON.parse(data);
assert.equal(Object.keys(cases).length, 31);
for (let t=6; t<=36; t++) {
  get('edge').value = String(t);
  get('edge').oninput();
  const runs = cases[t===6 ? 0 : t];
  const delta = runs[2][0]-runs[1][0];
  assert.equal(get('value').textContent, t===6 ? 'off' : String(t));
  assert.ok(summary().includes(delta===0 ? 'tie' : delta>0 ? 'later' : 'sooner'));
  const cards = get('cards').innerHTML.split('<article>').slice(1);
  assert.equal(cards.length, 3);
  runs.forEach(([span, bytes, stale, events],i) => {
    assert.ok(cards[i].includes('<strong>'+span+' clocks'));
    assert.ok(cards[i].includes(bytes+' B requested · '+stale+' discarded'));
    const rows = [...cards[i].matchAll(/<tr class="(\w+)"><td>(\d+)<\/td>/g)];
    assert.deepEqual(rows.map(m => [Number(m[2]),m[1]]), events.map(e => e.slice(0,2)));
    assert.deepEqual(events.at(-1), [t+span,'Publish']);
    assert.equal(events.filter(e => e[1]==='Discard').length, stale);
  });
}
get('double').onclick();
assert.equal(get('edge').value, '10');
assert.match(summary(), /4 clocks later/);
console.log('31 reset schedules, 93 transfer tables checked in Node');
