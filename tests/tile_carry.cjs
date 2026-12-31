const fs = require('node:fs');
const assert = require('node:assert/strict');
const html = fs.readFileSync('tile-carry.html','utf8');
const nodes = {};
for (const [,id] of html.matchAll(/ id="([^"]+)"/g)) {
    assert(!nodes[id]);
    nodes[id] = {style:{},checked:false};
}
for (const [,id,opt,v] of html.matchAll(/<select id="(\w+)"><option(?: value="(\w+)")?>([^<]+)/g))
    nodes[id].value=opt??v;
const [,max,value] = html.match(/id="step" .*?max="(\d+)" value="(\d+)"/);
Object.assign(nodes.step,{max,value});
nodes.traces.textContent = html.split('id="traces">')[1].split('</script>')[0];
const data = JSON.parse(nodes.traces.textContent);
require('node:vm').runInNewContext(html.split('<script>')[1].split('</script>')[0],{
    document:{getElementById:id=>nodes[id]}
});
assert.equal(nodes.v0.textContent,3280);
assert.equal(nodes.v3.textContent,42);
assert.match(nodes.info1.textContent,/^8 flips/);
assert.equal(Object.keys(data.records).length,48);
for (const [key,v] of Object.entries(data.records)){
    const ids=['pattern','order','width','stage','stalls'];
    key.split('/').forEach((part,j)=>{
        nodes[ids[j]].value=part;
        nodes[ids[j]].onchange();
    });
    for (const [id,index] of Object.entries({time:0,read:1,hidden:3,enable:8,v0:6,v1:9,v2:7,v3:10}))
        assert.equal(nodes[id].textContent,v[index]);
    for (let i=0;i<4;i++){
        const vals=[v[6],v[9],v[7],v[10]];
        assert.equal(nodes['b'+i].style.width,100*vals[i]/Math.max(vals[i],vals[i^1])+'%');
    }
    assert(nodes.take.textContent.includes(v[7]<v[10]?'more':'fewer'));
}
for (const [reset,run] of data.witness.entries()){
    nodes.reset.checked=!!reset;
    nodes.reset.onchange();
    assert(nodes.explain.textContent.includes(reset?'identical':'eight bits'));
    nodes.step.value='0';
    nodes.step.oninput();
    assert(nodes.back.disabled);
    for(let i=0;i<=+max;i++){
        if(i)nodes.next.onclick();
        assert.equal(+nodes.step.value,i);
        for (const [j,name] of ['clear','carry'].entries()){
            const row=run[name][0][i], html=nodes['bits'+j].innerHTML;
            assert.equal((html.match(/<mark>/g)||[]).length,row[13]);
            assert.deepEqual(html.replace(/<\/?mark>/g,'').split(' ').map(x=>parseInt(x,2)),
                             [row[10]&255,row[11]&255]);
            assert.equal(nodes['info'+j].textContent,row[13]+' flips · Sum '+row[9]+' · Add '+(row[12]?'on':'off'));
        }
    }
    assert(nodes.next.disabled);
    nodes.back.onclick();
    assert.equal(+nodes.step.value,+max-1);
}
console.log('48 schedule settings and 20 trace positions passed');
