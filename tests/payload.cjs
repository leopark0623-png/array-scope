'use strict';
const fs=require('node:fs'),vm=require('node:vm'),assert=require('node:assert/strict');
const read=p=>fs.readFileSync(p,'utf8'),html=read('payload.html');
const nodes=new Map([...html.matchAll(/ id="(\w+)"/g)].map(m=>[m[1],{}]));
const get=id=>nodes.get(id);
const scripts=[...html.matchAll(/<script src="(examples\/payload[^"]*)"/g)].map(m=>read(m[1]));
assert.equal(scripts.length,2);
const data=vm.runInNewContext(scripts.join('\n')+'\npayloadData',{document:{getElementById:get}});
const file='examples/payload.svg',plot=()=>get('plot').innerHTML;
assert.deepEqual(JSON.parse(JSON.stringify(data.probes)),JSON.parse(read('examples/payload-installed.json')));
if(process.argv.includes('--write')) fs.writeFileSync(file,plot()+'\n');
assert.equal(read(file),plot()+'\n');
assert.match(get('result').textContent,/Sorted by field 0\/6.*Distinct signatures 2\/6/);
const tally=[0,0,0];
for(const [i,a] of data.lines.entries()){
  for(const kind of ['0','1','swap','copy']){
    const fixed=kind==='0'||kind==='1';
    for(const [j,b] of data.lines.entries()){
      if(fixed?j>0:(i===j||kind==='swap'&&i>j)) continue;
      get('left').value=a; get('right').value=b; get('kind').value=kind;
      get('kind').onchange();
      assert.equal(get('right').disabled,fixed);
      const hits=[...get('result').textContent.matchAll(/(\d)\/6/g)].map(m=>Number(m[1]));
      assert.equal(hits.length,3);
      assert.equal((plot().match(/#ffb1ac/g)||[]).length,2*hits.reduce((x,y)=>x+y,0));
      hits.forEach((n,s)=>{tally[s]+=Number(n>0)});
      assert.equal((get('jobs').innerHTML.match(/>Yes</g)||[]).length,hits[2]);
    }
  }
}
assert.deepEqual(tally,[1191,1406,1457]);
for(let s=0;s<3;s++){
  get('suite').value=String(s);get('suite').onchange();
  assert.ok(get('stats').textContent.startsWith(tally[s].toLocaleString('en-US')));
}
get('left').value=get('right').value='D3';
get('left').onchange();
assert.match(get('result').textContent,/different bits/);
get('example').onclick();
assert.equal(read(file),plot()+'\n');
console.log('1,457 fault selections, 3 suites, reset and SVG verified');
