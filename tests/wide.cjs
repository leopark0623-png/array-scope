'use strict';
const fs=require('node:fs'),vm=require('node:vm'),assert=require('node:assert/strict');
const read=p=>fs.readFileSync(p,'utf8');
const html=read('return-lane.html');
const nodes=new Map([...html.matchAll(/ id="(wide\w+)"/g)].map(m=>[m[1],{}]));
const get=id=>nodes.get(id);
const scripts=[...html.matchAll(/<script src="(examples\/wide[^"]*)"/g)].map(m=>read(m[1]));
assert.equal(scripts.length,2);
const cases=vm.runInNewContext(scripts.join('\n')+'\nwideCases',{document:{getElementById:get}});
const plot=()=>get('widePlot').innerHTML;
assert.equal(cases.length,6);
assert.match(plot(),/63 · W2 stays over W3/);
assert.match(plot(),/12 fewer clocks/);
const file='examples/wide.svg';
if(process.argv.includes('--write')) fs.writeFileSync(file,plot()+'\n');
assert.equal(read(file),plot()+'\n');
get('wideSwap').onclick();
assert.match(plot(),/63 · W3 replaces W2/);
assert.match(get('wideInfo').textContent,/guarded uses W2 at clock 66/);
get('wideWait').onclick();
assert.match(plot(),/63 · W2 stays over W3/);
let selections=0;
cases.forEach(({modes,cols,inner},index)=>{
  get('wideCase').value=String(index);
  get('wideCase').onchange();
  const total=Math.ceil(cols/2)*(Math.ceil(inner/2)-1);
  assert.equal(get('wideUse').max,String(total));
  modes.forEach((rows,b)=>{
    get('wideMode').value=String(b);
    get('wideMode').onchange();
    assert.ok(plot().includes((b?'Serial':'Logical')+' delays'));
    for(let k=0;k<total;k++) {
      get('wideUse').value=String(k+1);
      get('wideUse').oninput();
      assert.ok(plot().includes('Merge '+(k+1)+' of '+total));
      assert.doesNotMatch(plot(),/undefined|NaN|null/);
      for(const {policy,uses,clocks,reads,decisions} of rows) {
        const [t,pos,tag]=uses[k];
        const info=get('wideInfo').textContent;
        assert.ok(info.includes(policy+' uses W'+tag+' at clock '+t+' '));
        assert.ok(plot().includes('Output '+pos));
        assert.equal(uses.length,total);
        assert.equal(uses.reduce((s,[,addr,,op])=>s+(op==='R'?(addr===cols-1?4:8):0),0),reads);
        for(const v of [clocks,reads]) assert.ok(plot().includes('>'+v+'</text>'));
        for(const [time,op,reason,a,b] of decisions) {
          const note=reason==='upgrade'?' replaces W':' stays over W';
          assert.ok((plot()+info).includes(time+' · W'+b+note+a));
          if(policy==='guarded') assert.equal(op==='J',reason==='read-wait');
        }
      }
      selections++;
    }
  });
});
for(const [group,n] of [['grid',1200],['mixed',496]]) {
  const lines=mode=>read('examples/wide-'+group+'-'+mode+'.csv').trim().split('\n').slice(1).map(r=>r.split(','));
  const serial=lines('serial'),logical=lines('logical');
  assert.equal(serial.length,n);
  assert.equal(logical.length,n);
  assert.equal(new Set(serial.map(r=>r.slice(0,4).join(','))).size,n);
  serial.forEach((r,i)=>{
    assert.deepEqual(r.slice(0,4),logical[i].slice(0,4));
    if(new Set(r[3].split('/')).size===1) assert.deepEqual(r,logical[i]);
    for(const v of [r,logical[i]]) {
      if(+v[14]===0) assert.deepEqual(v.slice(8,10),v.slice(10,12));
      if(+v[16]===0) assert.deepEqual(v.slice(10,12),v.slice(12,14));
    }
  });
}
for(const mask of ['1','0001','00011']) {
  const prior=read('examples/tail_order-'+mask+'.csv').trim().split('\n').slice(1);
  for(const mode of ['serial','logical']) {
    const grid=read('examples/wide-grid-'+mode+'.csv').trim().split('\n').slice(1).filter(s=>s.startsWith(mask+','));
    const rows=prior.map(s=>s.split(',')).filter(r=>r[3]===mode);
    assert.equal(rows.length,3*grid.length);
    rows.forEach(([m,a,b,,p,bytes,clocks],j)=>{
      const r=grid[Math.floor(j/3)].split(',');
      const start=4+2*['retain','first','unused'].indexOf(p);
      assert.deepEqual([m,a+'/'+b,bytes,clocks],[r[0],r[3],r[start],r[start+1]]);
    });
  }
}
console.log(selections,'merge selections, four data tables and 7200 baseline results checked');

// Recompute the comparison in the technical note from the saved rows.
for(const [key,expected] of Object.entries({
  'grid-logical':[11688,94011,11680,94007,11664,93938,6,1191,3],
  'grid-serial':[12232,94807,12220,94892,12192,94787,4,1195,1],
  'mixed-logical':[15928,74722,15388,74811,15432,74479,39,417,40],
  'mixed-serial':[15864,74579,15424,74748,15504,74631,47,406,43]
})) {
  const sums=Array(9).fill(0);
  const data=read('examples/wide-'+key+'.csv').trim().split('\n').slice(1);
  for(const row of data) {
    const r=row.split(',').slice(8,14).map(Number);
    r.forEach((v,i)=>sums[i]+=v);
    sums[7+Math.sign(r[5]-r[1])]++;
  }
  assert.deepEqual(sums,expected);
  console.log(key,'bytes/clocks for unused, wide, guarded and faster/equal/slower vs unused',sums.join(' '));
}
