'use strict';
const fs=require('node:fs'),vm=require('node:vm'),assert=require('node:assert/strict');
const html=fs.readFileSync('spill.html','utf8');
const nodes=new Map(Array.from(html.matchAll(/ id="(\w+)"/g),m=>[m[1],{}]));
const get=id=>nodes.get(id);
get('seek').value='20';
get('edge').value='57';
const data=vm.runInNewContext(fs.readFileSync(html.match(/<script src="([^"]+)"/)[1],'utf8')+
  html.split('<script>')[1].split('</script>')[0]+'\nspill',{document:{getElementById:get}});
const stores=[[[5,10],[20,31],[26,10],[34,31]],[[5,10],[20,31],[22,10],[30,31]],
              [[5,10],[19,10],[20,31],[27,52]]];
for(let t=0;t<=41;t++){
  get('seek').value=t;
  get('seek').oninput();
  stores.forEach((list,i)=>{
    let v='—';
    for(const [clock,value] of list)if(t>=clock)v=value;
    assert.equal(get('m'+i).textContent,'RAM '+v);
    assert(get('e'+i).textContent);
  });
}
for(const [key,t] of Object.entries({reset:13,issue:18,late:20,read:24,end:41})){
  get(key).onclick();
  assert.equal(get('clock').textContent,t+' / 41');
  if(t===24)assert.equal(get('e2').textContent,'Reload 31');
}
assert.equal(data.rows.length,249);
assert.equal(data.rows.filter(r=>r[2]>r[3]).length,115);
assert.equal(data.rows.filter(r=>r[2]===r[3]).length,134);
data.rows.forEach(([op,old,d,f],t)=>{
  get('edge').value=t;
  get('edge').oninput();
  assert(!get('detail').textContent.includes('undefined'));
  assert.equal(get('stats').textContent,(d-f)+' clocks saved');
  const bars=get('bars').innerHTML.split('<i ').slice(1);
  assert.equal(bars.length,249);
  assert(bars[t].includes('selected'));
});
get('peak').onclick();
assert.equal(get('edge').value,57);
assert.equal(get('stats').textContent,'30 clocks saved');
console.log('42 memory states per policy and 249 reset positions checked');
