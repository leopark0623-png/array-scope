'use strict';
const fs=require('node:fs'),vm=require('node:vm'),assert=require('node:assert/strict');
const html=fs.readFileSync('queue.html','utf8');
const nodes=new Map(Array.from(html.matchAll(/ id="(\w+)"/g),m=>[m[1],{}]));
const get=id=>nodes.get(id);
get('depth').value='106';get('slots').value='11';get('seek').value='6';
const data=vm.runInNewContext(fs.readFileSync(html.match(/<script src="([^"]+)"/)[1],'utf8')+
  html.split('<script>')[1].split('</script>')[0]+'\ndesign',{document:{getElementById:get}});
let count=0;
for(let d=1;d<=127;d++){
  get('depth').value=d;
  get('depth').oninput();
  assert.equal(get('slots').max,Math.min(32,256-2*d));
  for(let q=1;q<=get('slots').max;q++){
    get('slots').value=q;
    get('slots').oninput();
    const sizes=['panel','buffer','local','free'].map(id=>parseInt(get(id).textContent.replaceAll(',','')));
    assert.equal(sizes.reduce((a,b)=>a+b),2048);
    assert.equal(sizes[0],d*16);
    assert.equal(sizes[1],q*8);
    const cost=data.grid[d-1][q-1];
    assert.equal(get('cost').textContent,cost.toLocaleString('en-US')+' clocks');
    assert.equal(get('rate').textContent,(24576/cost).toFixed(2)+' MAC/clock');
    const bars=get('bars').innerHTML.split('<i ').slice(1);
    assert.equal(bars.length,32);
    assert(bars[q-1].includes('picked'));
    assert.equal(bars.filter(s=>s.includes('unused')).length,32-get('slots').max);
    count++;
  }
}
get('best').onclick();
assert.equal(get('cost').textContent,'1,049 clocks');
for(let t=0;t<=12;t++){
  get('seek').value=t;get('seek').oninput();
  if(t>=6 && t<=11){
    assert.equal(get('request').textContent,'—');
    assert.equal(get('put').textContent,'—');
  }
  if(t===8)assert.equal(get('response').textContent,'#2 drop');
  if(t===11)assert.equal(get('response').textContent,'#0 drop');
}
assert.equal(get('request').textContent,'#0');
get('reset').onclick();assert.equal(get('clock').textContent,'6 / 12');
assert.equal(count,3824);
console.log(count,'designs and 13 reset clocks checked');
