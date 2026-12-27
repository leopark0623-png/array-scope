'use strict';
const fs=require('node:fs'),vm=require('node:vm'),assert=require('node:assert/strict');
const read=f=>fs.readFileSync(f,'utf8');
const html=read('trace-reader.html');
const nodes=new Map([...html.matchAll(/ id="dd(\w+)"/g)].map(m=>[m[1],{}]));
const get=k=>nodes.get(k);
get('Time').value=html.match(/value="(\d+)" id="ddTime"/)[1];
get('Limit').value=html.match(/<select id="ddLimit">.*?selected>(\d+)/)[1];
const scripts=[...html.matchAll(/<script src="(examples\/dual_limits[^"]+)"/g)].map(m=>read(m[1]));
assert.equal(scripts.length,2);
const data=vm.runInNewContext(scripts.join('\n')+'\ndualLimits',
  {document:{getElementById:id=>get(id.slice(2))}});
const svg=()=>get('Chart').innerHTML;
const file='examples/dual_deadline.svg';
if(process.argv.includes('--write')) fs.writeFileSync(file,svg()+'\n');
assert.equal(svg()+'\n',read(file));
assert.match(get('Summary').textContent,/71 to 43 clocks/);
const designs=data.filter(([,q,r])=>q==='101' && r==='1010');
for(const limit of [146,147,148,149]) {
  get('Limit').value=String(limit);
  get('Limit').onchange();
  const peak=[];
  for(let t=0;t<55;t++) {
    get('Time').value=String(t);
    get('Time').oninput();
    const table=[],cmd=[];
    for(const [depth,q,r,rows] of designs) {
      const best=rows.filter(([s,j])=>s>=t && j[0]<=limit)
        .sort((a,b)=>a[2][0]-b[2][0] || a[0]-b[0])[0];
      const [s,j,p]=best;
      table.push(s,j[0],p[0]-t,65-p[0]+t);
      if(depth===2) peak.push(p[0]-t);
      cmd.push(['python3 -B examples/dual_deadline.py --replay',depth,q,r,limit,t,'peer'].join(' '));
    }
    assert.deepEqual([...get('Rows').innerHTML.matchAll(/<td>(.*?)<\/td>/g)].map(m=>+m[1]),table);
    assert.equal(get('Replay').textContent,cmd.join('\n'));
    assert.ok(svg().includes('Selected arrival '+t+'.'));
    assert.equal(svg().match(/r="4"/g).length,55);
    assert.equal(svg().match(/l5 5/g).length,55);
  }
  get('Worst').onclick();
  assert.equal(+get('Edge').textContent,peak.indexOf(Math.max(...peak)));
}
console.log('220 arrival and deadline combinations verified');
