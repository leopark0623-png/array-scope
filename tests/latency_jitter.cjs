'use strict';
const fs=require('node:fs'),vm=require('node:vm'),assert=require('node:assert/strict');
const read=f=>fs.readFileSync(f,'utf8');
const html=read('trace-reader.html');
const nodes=new Map([...html.matchAll(/ id="lj(\w+)"/g)].map(m=>[m[1],{}]));
const get=k=>nodes.get(k);
get('Time').value=html.match(/id="ljTime" min="0" max="54" value="(\d+)"/)[1];
get('Traffic').value=html.match(/id="ljTraffic">.*?value="(\d+)" selected/)[1];
const scripts=[...html.matchAll(/<script src="(examples\/latency_jitter[^"]+)"/g)].map(m=>read(m[1]));
assert.equal(scripts.length,2);
const data=vm.runInNewContext(scripts.join('\n')+'\nlatencyJitter',
  {document:{getElementById:id=>get(id.slice(2))}});
const svg=()=>get('Plot').innerHTML;
const file='examples/latency_jitter.svg';
if(process.argv.includes('--write')) fs.writeFileSync(file,svg()+'\n');
assert.equal(svg()+'\n',read(file));
for(const {limit,rows} of data) {
  get('Traffic').value=String(limit);
  get('Traffic').onchange();
  for(let t=0;t<55;t++) {
    get('Time').value=String(t);
    get('Time').oninput();
    const table=[],cmd=[],colors=[];
    for(const d of data) {
      const [s,[j,p,m,...edges],peer]=rows.find(v=>v[0]===d.starts[t]);
      const pattern=m.toString(2).padStart(8,'0').split('').reverse().map(v=>5+Number(v)).join(' ');
      table.push(String(s),String(j),String(peer[0]-t),pattern,String(p),edges.join(', ')||'None');
      cmd.push(['python3 -B examples/latency_jitter.py --replay',d.limit,limit,t,'joint'].join(' '));
      d.starts.forEach((start,a)=>{
        const [,joint,end]=rows.find(v=>v[0]===start);
        colors.push(joint[0]<=147 && end[0]<=65+a?'#6ce0ca':'#ffb178');
      });
    }
    assert.deepEqual([...get('Rows').innerHTML.matchAll(/<td>(.*?)<\/td>/g)].map(m=>m[1]),table);
    assert.deepEqual([...svg().matchAll(/width="9" height="40" rx="3" fill="(.*?)"/g)].map(m=>m[1]),colors);
    assert.equal(get('Commands').textContent,cmd.join('\n'));
    assert.equal(get('Edge').textContent,String(t));
  }
}
get('Case').onclick();
assert.equal(svg()+'\n',read(file));
assert.match(get('Rows').innerHTML,/5 5 5 5 5 5 6 5/);
assert.match(get('Summary').textContent,/Fixed five 26 · One slow read 7 · Any mix 0/);
console.log('165 selections and 27,225 deadline cells verified');
