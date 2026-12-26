'use strict';
const fs=require('node:fs'), vm=require('node:vm'), assert=require('node:assert/strict');
const read=p=>fs.readFileSync(p,'utf8');
const html=read('port-phase.html');
const nodes=new Map([...html.matchAll(/ id="(\w+)"/g)].map(m=>[m[1],{}]));
const el=id=>nodes.get(id);
el('timing').selectedIndex=0;
let focused;
el('matrix').querySelector=s=>({focus(){focused=s;}});
const scripts=[...html.matchAll(/<script src="([^"]+)"/g)].map(m=>read(m[1]));
assert.equal(scripts.length,2);
const data=vm.runInNewContext(scripts.join('\n')+'\nportPhase',{document:{getElementById:el}});
assert.match(el('result').textContent,/364 → 350/);
el('flip').onclick();
assert.match(el('result').textContent,/406 → 420/);
assert.match(el('why').textContent,/276/);
assert.deepEqual([...html.matchAll(/<option>([^<]+)<\/option>/g)].map(m=>m[1]),
                 Array.from(data.groups,g=>g.timing.join(' / ')));
for(const [k,g] of data.groups.entries()){
  el('timing').selectedIndex=k;
  el('timing').onchange();
  const grid=[...el('matrix').innerHTML.matchAll(/>([+-]?\d+)<\/button>/g)].map(m=>+m[1]);
  assert.equal(grid.length,40);
  assert.deepEqual([-1,0,1].map(sign=>grid.filter(d=>Math.sign(d)===sign).length),
                   k===0?[1,27,12]:[0,40,0]);
  for(const [n,pair] of g.cases.entries()){
    el('matrix').onclick({target:{dataset:{n:String(n)}}});
    assert.equal(focused,'[data-n="'+n+'"]');
    assert.equal(el('selection').textContent,'Request phase '+n%8+' · Return phase '+Math.floor(n/8));
    assert.equal(grid[n],pair[1].finish-pair[0].finish);
    assert.equal((el('matrix').innerHTML.match(/aria-pressed="true"/g)||[]).length,1);
    const stats=[...el('stats').innerHTML.matchAll(/<td>(\d+)<\/td>/g)].map(m=>+m[1]);
    const ledger=[...el('ledger').innerHTML.matchAll(/<td>([^<]+)<\/td>/g)].map(m=>m[1]);
    for(const run of pair){
      const costs=[0,0,0];
      for(const [word,id,t,grant,due,back,stale] of run.rows){
        assert.equal(grant%8,n%8);
        assert.equal(back%5,Math.floor(n/8));
        assert.equal(Boolean(stale),data.resets.some(r=>t<r && r<=back));
        assert.deepEqual(ledger.splice(0,6),[id,t,grant,due,back,stale?'Cancelled':'Live'].map(String));
        costs[0]+=grant-t; costs[1]+=due-grant; costs[2]+=back-due;
      }
      assert.deepEqual(stats.splice(0,6),[run.rows.length,...costs,run.publish,run.finish]);
    }
    assert.equal(stats.length+ledger.length,0);
  }
}

function figure(cases){
  const ink='#142f44', muted='#496376', green='#006b59', orange='#9b3714';
  let svg='<svg xmlns="http://www.w3.org/2000/svg" width="840" height="450" viewBox="0 0 840 450" role="img" aria-label="One phase favours retention, 27 tie, 12 are slower."><rect width="840" height="450" fill="#f6f9fa"/><g font-family="DejaVu Sans,sans-serif">';
  function label(x,y,msg,size=14,color=ink,weight=400,anchor='start'){
    svg+='<text x="'+x+'" y="'+y+'" text-anchor="'+anchor+'" font-size="'+size+'" font-weight="'+weight+'" fill="'+color+'">'+msg+'</text>';
  }
  label(26,35,'Same bandwidth, different winner',24,ink,700);
  label(26,61,'Finish with both slots minus head only, in clocks   /   First read 12   /   Retry 103',15,muted);
  label(26,99,'Return',13,muted,700);
  label(105,99,'Request phase  ·  one opportunity every 8 clocks',13,muted,700);
  for(let a=0;a<8;a++)label(147+a*89,127,a,14,ink,700,'middle');
  for(let b=0;b<5;b++){
    label(53,158+b*39,b,14,ink,700,'middle');
    for(let a=0;a<8;a++){
      const [x,y]=cases[b*8+a],d=y.finish-x.finish;
      svg+='<rect x="'+(105+a*89)+'" y="'+(136+b*39)+'" width="84" height="34" rx="5" fill="'+
        (d===0?'#e4ecf2':d<0?'#9bdfcc':'#ffd3b6')+'"/>';
      label(147+a*89,158+b*39,(d>0?'+':'')+d,15,d===0?muted:d<0?green:orange,d===0?400:700,'middle');
    }
  }
  label(26,356,'Return phase 0',15,ink,700);
  for(let a=0;a<2;a++){
    const [x,y]=cases[a];
    label(26+410*a,387,'Request '+a+'     '+x.finish+' → '+y.finish+' clocks',18,a?orange:green,700);
  }
  label(26,426,'ArrayScope   /   Synthetic C++ traces   /   One return opportunity every 5 clocks',14,muted);
  return svg+'</g></svg>\n';
}
const svg=figure(data.groups[0].cases), file='examples/port_phase.svg';
if(process.argv.includes('--write'))fs.writeFileSync(file,svg);
assert.equal(read(file),svg);
console.log('Checked all 120 phase selections, transaction rows, totals and figure');
