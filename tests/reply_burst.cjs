'use strict';
const fs=require('node:fs'),vm=require('node:vm'),assert=require('node:assert/strict');
const read=p=>fs.readFileSync(p,'utf8'),html=read('trace-reader.html');
const nodes=new Map([...html.matchAll(/ id="([\w-]+)"([^>]*)/g)].map(m=>
  [m[1],{value:m[2].match(/value="(\d+)"/)?.[1]}]));
const get=id=>nodes.get(id);
get('burstCapture').value=html.match(/id="burstCapture"><option value="(\d+)"/)[1];
const scripts=[...html.matchAll(/<script src="(examples\/reply_burst[^"]*)"/g)].map(m=>read(m[1]));
assert.equal(scripts.length,2);
const data=vm.runInNewContext(scripts.join('\n')+'\nreplyBurst',{document:{getElementById:get}});
const file='examples/reply_burst.svg',plot=()=>get('burstChart').innerHTML;
if(process.argv.includes('--write'))fs.writeFileSync(file,plot()+'\n');
assert.equal(read(file),plot()+'\n');
assert.match(get('burstGrants').textContent,/Burst 2 accepted S3 at 50, D1 at 55, D0 at 60/);
assert.equal(data.panels.length,2);
for(const {edge,times,install,mux} of data.panels){
  get('burstReset').value=String(edge);
  get('burstReset').oninput();
  assert.doesNotMatch(plot(),/undefined|NaN|Infinity/);
  for(const row of mux)for(const [t,s,d,choice,ready] of row){
    const name=choice?'D'+d:'S'+s;
    assert.ok(plot().includes('>'+name+'</text>'));
    if(ready)assert.ok(get('burstGrants').textContent.includes(name+' at '+t));
  }
  for(const t of times)assert.ok(plot().includes(t+' clocks total'));
  for(const t of install)assert.ok(plot().includes('Install at '+t));
  if(edge===44)assert.match(get('burstGrants').textContent,/Burst 2 accepted S3 at 45, S5 at 50/);
}
assert.match(get('burstClocks').textContent,/9 clocks later.*tied/);
for(const [i,expected] of [/9 clocks later.*tied/,/9 clocks earlier.*tied/,/9 clocks earlier.*18 clocks earlier/].entries()){
  get('burstCapture').value=String(i);
  get('burstCapture').oninput();
  assert.match(get('burstClocks').textContent,expected);
  const cells=[...get('burstCaptureRows').innerHTML.matchAll(/<td>(\d+)<\/td>/g)].map(m=>Number(m[1]));
  assert.deepEqual(cells,Array.from(data.capture[i].flat()));
}
assert.equal(data.points.length,33);
for(const [d,...rows] of data.points){
  get('burstDelay').value=String(d);
  get('burstDelay').oninput();
  const cells=[...get('burstRows').innerHTML.matchAll(/<td>(\d+)<\/td>/g)].map(m=>Number(m[1]));
  assert.deepEqual(cells,rows.flat());
  const best=Math.min(...rows.map(row=>row[4]));
  assert.ok(get('burstSummary').textContent.includes('Delay '+d+' · Earliest publication in '+best+' clocks'));
  if(d===32)assert.match(get('burstSummary').textContent,/103 clocks. Burst 2\.$/);
  if(d>=60)assert.match(get('burstSummary').textContent,/Spill first \/ Burst 1 \/ Burst 2 \/ Dedicated/);
}
console.log('Shared reply lane checked at both resets, three capture modes and 33 write delays');
