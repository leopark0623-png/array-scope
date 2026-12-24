'use strict';
const fs=require('node:fs'),vm=require('node:vm'),assert=require('node:assert/strict');
const html=fs.readFileSync('posted.html','utf8');
const nodes=new Map(Array.from(html.matchAll(/ id="(\w+)"/g),m=>[m[1],{}]));
const get=id=>nodes.get(id);
get('delay').value='14';
get('service').value='32';
get('slots').value='3';
const data=vm.runInNewContext(fs.readFileSync(html.match(/<script src="([^"]+)"/)[1],'utf8')+
  html.split('<script>')[1].split('</script>')[0]+'\nposted',{document:{getElementById:get}});
for(let d=1;d<=64;d++){
  get('delay').value=d;
  get('delay').oninput();
  const bars=[...get('chart').innerHTML.matchAll(/<strong>(\d+) clocks/g)];
  assert.equal(bars.length,4);
  bars.forEach((bar,i)=>assert.equal(+bar[1],data.sweep[d-1][i][0]));
}
for(const [name,t] of [['early',14],['edge',15],['long',64]]){
  get(name).onclick();
  assert.equal(get('latency').textContent,t+' clocks');
}
for(const d of [8,32]){
  get('service').value=d;
  get('service').onchange();
  const rows=data.grid[d].rows;
  for(let s=1;s<=16;s++){
    get('slots').value=s;
    get('slots').oninput();
    const [cost,read,write]=rows[s-1][3];
    assert.equal(get('cost').textContent,cost);
    assert.equal(get('traffic').textContent,(read+write)+' B');
    assert.equal(get('plot').innerHTML.match(/<circle /g).length,16);
    assert(!get('plot').innerHTML.includes('NaN'));
    assert(get('result').textContent.startsWith((8*s)+' B in slots, '+(128-8*s)+' B'));
  }
  get('best').onclick();
  assert.equal(get('slots').value,3);
  assert.equal(get('cost').textContent,d===8?632:1664);
}
console.log('64 delay settings, 32 capacity settings and controls checked');
