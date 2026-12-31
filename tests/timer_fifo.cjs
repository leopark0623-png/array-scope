const html = require('node:fs').readFileSync('timer-fifo.html','utf8');
const assert = require('node:assert/strict');
const nodes = {};
for (const [,id] of html.matchAll(/ id="([^"]+)"/g)) {
    assert(!nodes[id]);
    nodes[id] = {};
}
for (const [,id,options] of html.matchAll(/<select id="(\w+)">(.+?)<\/select>/g)) {
    const selected = options.match(/<option(?: value="(\d+)")? selected>([^<]+)/);
    nodes[id].value = selected[1] ?? selected[2];
}
nodes.data.textContent = html.split('id="data">')[1].split('</script>')[0];
const data = JSON.parse(nodes.data.textContent);
require('node:vm').runInNewContext(html.split('<script>')[1].split('</script>')[0],{
    document:{getElementById:id=>nodes[id]}
});
const read = id => nodes[id].textContent;
const fmt = n => n.toLocaleString('en-US');
assert.match(read('difference'),/336/);
const seen = new Set();
for (const r of data) {
    const choice = [0,1,r.due-2,r.due-1,r.due,r.due+1].indexOf(r.opening);
    const values = [r.final,r.resets,r.depth,choice];
    seen.add(values.join());
    ['batch','resets','depth','opening'].forEach((id,i) => {
        nodes[id].value = String(values[i]);
        nodes[id].onchange();
    });
    assert.equal(read('due'),'Deadline '+fmt(r.due));
    assert.equal(read('capture').includes('lost'),!r.stored);
    for (const key of ['safe','naive']) {
        assert.equal(read(key+'Total'),fmt(r[key+'_total'])+' clocks');
        assert.ok(read(key+'Read').includes(r[key]<0?'No reading':fmt(r[key])));
        assert.ok(read(key+'Read').endsWith(String(r[key+'_pause'])));
    }
    const rows = nodes.events.innerHTML.split('</tr>');
    assert.equal(rows.pop(),'');
    assert.equal(rows.length,r.edges.length);
    r.edges.forEach(([age,tag,v,take,apply,stored,count],i) => {
        const cells = Array.from(rows[i].matchAll(/<td>(.*?)<\/td>/g),m=>m[1]);
        assert.deepEqual(cells.slice(0,4),[fmt(age),tag<0?'–':String(tag),v<0?'–':fmt(v),String(count)]);
        assert.ok(cells[4].startsWith(apply?'Use':take?'Discard':v<0?'Empty':'Hold'));
        assert.equal(cells[4].includes('due'),age===r.due);
    });
}
assert.equal(seen.size,240);
for (const [id,pattern] of [['full',/lost/],['tie',/10,832/],['miss',/No reading/],['wrap',/336/]]) {
    nodes[id].onclick();
    assert.match(read(id==='full'?'capture':id==='wrap'?'difference':'safeRead'),pattern);
}
console.log('240 restart tables and four presets passed');
