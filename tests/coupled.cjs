'use strict';
const fs=require('node:fs'),vm=require('node:vm'),assert=require('node:assert/strict');
const read=p=>fs.readFileSync(p,'utf8'),html=read('trace-reader.html');
const nodes=new Map([...html.matchAll(/ id="(\w+)"/g)].map(m=>[m[1],{}]));
const get=id=>nodes.get(id);
const scripts=[...html.matchAll(/<script src="(examples\/coupled[^"]*)"/g)].map(m=>read(m[1]));
assert.equal(scripts.length,2);
const data=vm.runInNewContext(scripts.join('\n')+'\ncoupledData',{document:{getElementById:get}});
const file='examples/coupled.svg',plot=()=>get('liveChart').innerHTML;
if(process.argv.includes('--write'))fs.writeFileSync(file,plot()+'\n');
assert.equal(read(file),plot()+'\n');
assert.match(get('liveSummary').textContent,/29 clocks sooner/);
get('liveReverse').onclick();
assert.match(get('liveReason').textContent,/at 60/);
assert.match(plot(),/>113<\/text>/);
let n=0;
for(const first of [4,8,12,17,23])for(const retry of [1,24])
for(const ready of ['1','1111000','1'.repeat(16)+'0'.repeat(12)])
for(const resets of [[],[6],[12],[18],[27],[35],[48],[52,53],[60],[90]]){
  const row=data[n];
  assert.equal(JSON.stringify(row.slice(0,4)),JSON.stringify([first,retry,ready,resets]));
  get('latency').selectedIndex=Math.floor(n/60);
  get('retry').selectedIndex=Math.floor(n/30)%2;
  get('sink').selectedIndex=Math.floor(n/10)%3;
  get('resetEdge').selectedIndex=n%10;
  get('sink').onchange();
  assert.doesNotMatch(plot(),/NaN|undefined|Infinity/);
  const nums=[...plot().matchAll(/font-size="16"[^>]*>(\d+)<\/text>/g)].map(m=>Number(m[1]));
  assert.equal(JSON.stringify(nums),JSON.stringify(row[4].flat()));
  n++;
}
assert.equal(n,data.length);
get('liveDefault').onclick();
assert.equal(read(file),plot()+'\n');
console.log(n,'capture settings verified');
