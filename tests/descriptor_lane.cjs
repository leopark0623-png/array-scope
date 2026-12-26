'use strict';
const fs=require('node:fs'),vm=require('node:vm'),assert=require('node:assert/strict');
const read=p=>fs.readFileSync(p,'utf8'),html=read('trace-reader.html');
const nodes=new Map([...html.matchAll(/ id="([\w-]+)"([^>]*)/g)].map(m=>
  [m[1],{value:m[2].match(/value="(\d+)"/)?.[1]}]));
const get=id=>nodes.get(id);
const scripts=[...html.matchAll(/<script src="(examples\/descriptor_lane[^"]*)"/g)].map(m=>read(m[1]));
assert.equal(scripts.length,2);
const data=vm.runInNewContext(scripts.join('\n')+'\ndescriptorLane',{document:{getElementById:get}});
const file='examples/descriptor_lane.svg',plot=()=>get('laneChart').innerHTML;
if(process.argv.includes('--write'))fs.writeFileSync(file,plot()+'\n');
assert.equal(read(file),plot()+'\n');
assert.match(get('laneSummary').textContent,/Latency 60 .*122 → 122/);
assert.equal(data.losses.length,12);
assert.equal(data.points.length,33);
for(const [i,[args,times,installs,overlap]] of data.losses.entries()){
  get('laneLoss').value=String(i+1);
  get('laneLoss').oninput();
  times.forEach((t,k)=>assert.equal(get('lane'+k).textContent,String(t)));
  assert.equal(times[1]-times[0],5);
  assert.equal(times[3],times[2]);
  assert.ok(get('laneCase').textContent.includes('Reset '+args[0]));
  assert.ok(get('laneCase').textContent.includes(overlap[1].join(' and ')));
  assert.ok(get('laneCase').textContent.includes(installs[1]+' to '+installs[3]));
}
for(const [d,a,b] of data.points){
  get('laneDelay').value=String(d);
  get('laneDelay').oninput();
  assert.doesNotMatch(plot(),/undefined|NaN|Infinity/);
  assert.ok(plot().includes('latency '+d+'</title>'));
  assert.ok(get('laneSummary').textContent.includes(a[4]+' → '+b[4]));
  assert.equal(a[0]-b[0]-b[3],a[4]-b[4]);
  assert.equal(a[4]-b[4],d<50?20:d<55?15:d<60?5:0);
}
console.log('12 port comparisons and 33 latency positions checked');
