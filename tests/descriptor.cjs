'use strict';
const fs=require('node:fs'), vm=require('node:vm'), assert=require('node:assert/strict');
const html=fs.readFileSync('descriptor.html','utf8');
const nodes=new Map([...html.matchAll(/ id="(\w+)"/g)].map(m=>[m[1],{}]));
const get=id=>nodes.get(id);
get('records').textContent=html.match(/application\/json">(.+?)<\/script>/)[1];
get('edge').value='0';
get('phase').value='0';
get('read').value='1';
vm.runInNewContext(html.split('<script>')[1].split('</script>')[0],{document:{getElementById:get}});
assert.equal(get('cost').textContent,'+8 clocks');
const records=Object.entries(JSON.parse(get('records').textContent));
assert.equal(records.length,64);
for(const [key,[a,b]] of records){
  const values=key.split('-');
  ['edge','phase','read'].forEach((id,i)=>{
    get(id).value=values[i];
    get(id).onchange();
  });
  for(const [id,r] of [['pre',a],['post',b]]){
    assert.equal(get(id).innerHTML.replace(/<[^>]+>/g,''),r[0]);
    assert.equal(r[0].indexOf('V')%8,Number(values[1]));
  }
  assert.equal(get('cost').textContent,a[1]===b[1]?'Same finish':'+8 clocks');
  assert.equal(get('why').textContent.includes('discarded '+b[2]+' configuration bytes.'),true);
}
console.log('Descriptor viewer verified all 64 pairs');
