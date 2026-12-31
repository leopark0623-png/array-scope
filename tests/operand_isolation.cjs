const assert = require('node:assert/strict');
const html = require('node:fs').readFileSync('operand-isolation.html','utf8');
const nodes = {};
for (const [,id] of html.matchAll(/ id="([^"]+)"/g)) {
    assert(!nodes[id]);
    nodes[id] = {style:{},value:'0'};
}
nodes.data.textContent = html.split('id="data">')[1].split('</script>')[0];
const traces = JSON.parse(nodes.data.textContent);
require('node:vm').runInNewContext(html.split('<script>')[1].split('</script>')[0],{
    document:{getElementById:id=>nodes[id]}
});
assert.match(nodes.note.textContent,/previous product/);
assert.equal(nodes.bar1.style.width,'100%');
assert.equal(nodes.tick.value,1);
let positions=0;
for (const [i,t] of traces.entries()) {
    nodes.case.value=String(i);
    nodes.case.onchange();
    assert.equal(nodes.tick.max,t.ops.length-1);
    assert.equal(nodes.cell.value,'0');
    assert.ok(nodes.reason.textContent.length>40);
    for (let j=0;j<3;j++) {
        assert.equal(nodes['x'+j].textContent,t.totals[1+2*j]);
        assert.equal(nodes['y'+j].textContent,t.totals[2+2*j]);
    }
    for (let z=0;z<4;z++) {
        nodes.cell.value=String(z);
        nodes.cell.onchange();
        nodes.tick.value='0';
        nodes.tick.oninput();
        assert(nodes.prev.disabled);
        for (let k=0;k<t.ops.length;k++) {
            if (k) nodes.next.onclick();
            assert.equal(+nodes.tick.value,k);
            const row=t.rows[4*k+z];
            assert(nodes.state.textContent.endsWith('Sum '+row[7]));
            const markup=nodes.pins.innerHTML.split('<tr>').slice(1);
            assert.equal(markup.length,3);
            markup.forEach((s,j)=>{
                const p=8+4*j;
                const bits=Array.from(s.matchAll(/<code>(.*?)<\/code>/g),
                    m=>parseInt(m[1].replace(/<\/?mark>/g,''),2));
                assert.deepEqual(bits,[row[p]&255,row[p+1]&255]);
                assert.equal((s.match(/<mark>/g)||[]).length,row[p+3]);
                const delta=row[p+2]?row[p]*row[p+1]:'Off';
                assert(s.endsWith('<td>'+row[p+3]+'</td><td>'+delta+'</td></tr>'));
            });
            if(t.ops[k]==='H') assert.match(nodes.note.textContent,/stall/);
            positions++;
        }
        assert(nodes.next.disabled);
        nodes.prev.onclick();
        assert.equal(+nodes.tick.value,t.ops.length-2);
    }
}
console.log(positions+' PE-clock views including highlighted bits and signed deltas passed');
