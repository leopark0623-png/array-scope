// Exercise the offline script without a browser or external dependencies.
const assert = require('node:assert/strict');
const html = require('node:fs').readFileSync('read-channel.html','utf8');
const elements = {};
for (const [tag,id] of html.matchAll(/<[^>]+ id="([^"]+)"[^>]*>/g)) {
    assert(!elements[id]);
    elements[id] = {value:tag.match(/ value="(\d+)"/)?.[1] ?? '0'};
}
elements.data.textContent = html.split('id="data">')[1].split('</script>')[0];
const {examples,stalls} = JSON.parse(elements.data.textContent);
require('node:vm').runInNewContext(html.split('<script>')[1].split('</script>')[0],{
    document:{getElementById:id=>elements[id]}
});
const read = id => elements[id].textContent;
function select(id,n) {
    elements[id].value = String(n);
    elements[id].oninput();
}
assert.equal(read('gain'),'145,760');
const boundaries = [
    [3556,1144,145760],[3604,726,107304],[3656,640,96640],
    [3670,576,92800],[3702,512,88576],[3800,0,0]
];
const fmt = n => n.toLocaleString('en-US');
for (let t=0;t<=3800;t++) {
    select('age',t);
    const [,n,total] = boundaries.find(([end]) => t<=end);
    assert.equal(read('gain'),fmt(total));
    assert.equal(read('wins'),fmt(n)+' faster · '+fmt(12197-n)+' unchanged · 0 slower');
    if (t===3548 || t===3549) assert.equal(read('limit').startsWith('All samples arrive'),t===3548);
}
for (let i=0;i<3;i++) {
    select('pick',i);
    const runs = examples[i][3], [fast,base] = runs;
    for (const age of [base[1],base[1]+1]) {
        select('age',age);
        assert.equal(read('decision').includes('expired'),age>base[1]);
        for (let d=0;d<=8;d++) {
            select('stall',d);
            const [,w,t,l,,sum,peak] = stalls[d];
            assert.equal(read('counts'),fmt(w)+' faster · '+fmt(t)+' unchanged · '+fmt(l)+' slower');
            assert.ok(read('penalty').includes(fmt(peak)));
            assert.ok(read('sum').includes(fmt(sum)));
            const wait = d ? runs[d+1] : fast, compute = age<=base[1] ? fast : base;
            const rows = elements.jobs.innerHTML.match(/<tr>.*?<\/tr>/g);
            assert.equal(rows.length,14);
            rows.forEach((row,j) => {
                const numbers = row.replace(/<[^>]*>/g,' ').replaceAll(',','').trim().split(/\s+/).map(Number);
                const k=j+4, end=base[k];
                assert.deepEqual(numbers,[51+j,end,compute[k]-end,wait[k]-end]);
            });
        }
    }
}
for (const [id,n] of [['edge',145760],['miss',107304],['tail',88576],['loss',145760]]) {
    elements[id].onclick();
    assert.equal(read('gain'),fmt(n));
}
assert.match(read('explain'),/10 earlier/);
assert.match(elements.jobs.innerHTML,/\+288/);
console.log('3801 response ages, 54 job tables and four presets passed');
