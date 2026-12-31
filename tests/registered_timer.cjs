const html = require('node:fs').readFileSync('registered-timer.html','utf8');
const assert = require('node:assert/strict');
const nodes = {};
for (const [,id] of html.matchAll(/ id="([^"]+)"/g)) {
    assert(!nodes[id]);
    nodes[id] = {dataset:{},checked:false};
}
for (const [,id,opt,v] of html.matchAll(/<select id="(\w+)"><option(?: value="(\d+)")?>([^<]+)/g))
    nodes[id].value = opt ?? v;
nodes.step.value='2';
nodes.data.textContent=html.split('id="data">')[1].split('</script>')[0];
require('node:vm').runInNewContext(html.split('<script>')[1].split('</script>')[0],{
    document:{getElementById:id=>nodes[id]}
});
const read = id=>nodes[id].textContent;
const fmt = v=>v.toLocaleString('en-US');
assert.match(read('result'),/188/);
const rows=JSON.parse(nodes.data.textContent).cases;
let count=0;
for(const [n,d,s,opening,r,m] of rows){
    const k=[1,3702-n*s,3703-n*s].indexOf(opening);
    for(const equal of [false,true]){
        for(const [key,val] of Object.entries({n,d,s,k})){
            nodes[key].value=String(val);
            nodes[key].onchange();
        }
        nodes.match.checked=equal;
        nodes.match.onchange();
        assert.equal(nodes.match.disabled,d===4);
        assert.equal(nodes.match.checked,equal&&d<4);
        const other=equal&&d<4?m:r;
        for(const [key,[stored,age,last,time]] of [['r',other],['m',m]]){
            assert.equal(read(key+'Time'),fmt(time)+' clocks');
            assert.ok(read(key+'Read').endsWith('Pause '+last));
            assert.ok(read(key+'Read').startsWith(!stored?'Full':age<0?'Expired':'Used at age '+fmt(age)));
        }
        assert.equal(read('result').includes('188'),other[3]!==m[3]);
        assert.ok(read('service').includes('age '+fmt(opening)+' '));
        if(!equal||d<4) count++;
    }
}
for(const [key,pattern] of [['tie',/3,702/],['late',/Expired/],['equal',/Matching/],['reuse',/188/]]){
    nodes[key].onclick();
    assert.match(read(['tie','late'].includes(key)?'mRead':'result'),pattern);
}
const expected=[['10,986','Empty'],['10,986','Empty'],['10,832','10,986'],['Empty','10,832'],['Empty','Empty']];
expected.forEach(([q,r],i)=>{
    nodes.step.value=String(i);
    nodes.step.oninput();
    assert.deepEqual([read('qValue'),read('oValue')],[q,r]);
});
assert.equal(count,336);
console.log('336 control settings, 4 presets and 5 register states passed');
