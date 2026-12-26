'use strict';
const fs=require('node:fs'),vm=require('node:vm'),assert=require('node:assert/strict');
const read=p=>fs.readFileSync(p,'utf8'),html=read('trace-reader.html');
const nodes=new Map([...html.matchAll(/ id="([\w-]+)"/g)].map(m=>[m[1],{}]));
const get=id=>nodes.get(id),pick=get('recoveryCase'),record=get('recoveryRecord');
const options=html.match(/id="recoveryCase">([^]*?)<\/select>/)[1];
const choices=[...options.matchAll(/option value="(\d+)"/g)].map(m=>m[1]);
assert.deepEqual(choices,['0','1','2','3','4','5']);
pick.value=choices[0];
record.value=html.match(/id="recoveryRecord"[^>]*value="(\d+)"/)[1];
const scripts=[...html.matchAll(/<script src="(examples\/retry_guard[^"]*)"/g)].map(m=>read(m[1]));
assert.equal(scripts.length,2);
vm.runInNewContext(scripts.join('\n'),{document:{getElementById:get}});
const file='examples/retry_guard.svg',plot=()=>get('recoveryChart').innerHTML;
if(process.argv.includes('--write'))fs.writeFileSync(file,plot()+'\n');
assert.equal(read(file),plot()+'\n');
assert.match(get('recoverySummary').textContent,/Eager issued at 95.*Head issued at 190.*Spare issued at 173/);
const ends=[[274,369,352],[377,369,369],[328,270,313],[334,415,359],[323,276,276],[248,315,322]];
for(const value of choices){
  pick.value=value;
  pick.onchange();
  for(let i=0;i<4;i++){
    record.value=String(i);
    record.oninput();
    assert.doesNotMatch(plot(),/undefined|NaN|Infinity|width="-/);
    assert.ok(plot().includes('record '+i+'</title>'));
    const rows=get('recoveryRows').innerHTML.split('</tr>');
    const dates=[...get('recoverySummary').textContent.matchAll(/issued at (\d+) and delivered at (\d+)/g)];
    assert.equal(dates.length,3);
    dates.forEach(([,issue,delivery],k)=>{
      assert.ok(Number(issue)<Number(delivery));
      assert.equal(rows[k].match(/<td>([\d, ]+)<\/td>/)[1].split(', ').pop(),issue);
      assert.ok(rows[k].endsWith('<td>'+ends[value][k]+'</td>'));
      assert.ok(plot().includes('>'+delivery+'</text>'));
    });
  }
}
console.log('Verified 24 record selections across six recovery cases');
