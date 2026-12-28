const fs=require('node:fs'),vm=require('node:vm'),assert=require('node:assert/strict');
const html=fs.readFileSync('tile-origin.html','utf8');
function element(){
  return {children:[],appendChild(child){this.children.push(child)},setAttribute(k,v){this[k]=v}};
}
const nodes={};
for(const [,id] of html.matchAll(/ id="(\w+)"/g)){
  assert(!nodes[id]);
  nodes[id]=element();
}
const ctx=vm.createContext({document:{getElementById:id=>nodes[id],createElement:element}});
for(const [,src,code] of html.matchAll(/<script(?: src="([^"]+)")?>([\s\S]*?)<\/script>/g)){
  vm.runInContext(src?fs.readFileSync(src,'utf8'):code,ctx);
}
const n=id=>nodes['pc'+id], buttons=n('Bars').children;
assert.equal(buttons.length,6);
assert.match(n('Detail').textContent,/43 · Advance · Held 1B1917050301EFED/);
assert.match(n('Rows').innerHTML, /<td>43<\/td><td>1<\/td><td>1<\/td>/);
assert.match(n('Rows').innerHTML, /<td>44<\/td><td>1<\/td><td>1<\/td>/);
n('Next').onclick();
assert.match(n('Detail').textContent,/44 · Advance · Accepted 1B1917050301EFED/);
n('Write').onclick();
assert.match(n('Detail').textContent,/19 · Store · Held 04F7FFFFA4F8FFFF/);
n('Drain').onclick();
assert.match(n('Detail').textContent,/112 · Drain · Held/);
n('Reset').onclick();
assert.match(n('Detail').textContent,/113 · Reset · No transfer/);
n('Next').onclick();
assert.match(n('Detail').textContent,/114 · Load/);
const counts=[381,399,381,234,457,573];
buttons.forEach((btn,i)=>{
  btn.onclick();
  assert.equal(btn['aria-pressed'],'true');
  assert.equal(buttons.filter(b=>b['aria-pressed']==='true').length,1);
  assert.equal(n('Time').max,counts[i]-1);
  assert(n('Stats').textContent.includes(counts[i]+' clocks'));
  for(let t=0;t<counts[i];t++){
    n('Time').oninput({target:{value:String(t)}});
    assert(n('Rows').innerHTML.includes('<tr class="focus"><td>'+t+'</td>'));
    assert(n('Detail').textContent.startsWith('Clock '+t+' ·'));
    assert(!/undefined|NaN/.test(n('Rows').innerHTML+n('Detail').textContent));
  }
  assert(n('Next').disabled);
});
n('Read').onclick();
n('Prev').onclick();
assert.match(n('Detail').textContent,/42 · Load/);
console.log('Port viewer checked',counts.reduce((x,y)=>x+y),'clocks');
const sw=id=>nodes['sw'+id];
assert.match(sw('Strip').innerHTML,/19 · Wait.*<mark>05<\/mark>/);
sw('Miss').onclick();
assert.match(sw('Strip').innerHTML,/<mark>0B<\/mark>/);
assert.match(sw('Verdict').textContent,/Exact · Detected at 19.*Indexed · Missed at 19/);
assert.equal(sw('Verdict').className,'collision');
sw('Pair').onclick();
assert.match(sw('Verdict').textContent,/Indexed · Detected at 19.*0x10/);
sw('Clear').onclick();
assert.match(sw('Verdict').textContent,/Exact · Stable.*Indexed · Stable/);
for(const [i,btn] of sw('Bits').children.entries()){
  btn.onclick();
  assert.equal(btn['aria-pressed'],'true');
  assert.match(sw('Verdict').textContent,/Indexed · Detected at 19/);
  assert.equal(parseInt(sw('Verdict').textContent.split('0x')[1],16),2*i+1);
  btn.onclick();
}
assert.equal(sw('Bits').children.length,64);
sw('Source').onclick();
assert.match(n('Detail').textContent,/19 · Store · Held 04F7FFFFA4F8FFFF/);

const sr = id => nodes['sr'+id];
assert.equal(sr('Cases').children.length,5);
assert.match(sr('Report').textContent,/Accepted data · clock 35/);
for (const [i,b] of sr('Cases').children.entries()) {
  b.onclick();
  assert.equal(b['aria-pressed'],'true');
  assert.equal(sr('Cases').children.filter(k=>k['aria-pressed']==='true').length,1);
  const rows = sr('Rows').innerHTML;
  assert.equal(rows.split('<tr ').length-1,8);
  assert.equal(rows.split('<mark>A5</mark>').length-1,[0,3,1,2,3][i]);
  if (i>=3) assert.ok(rows.includes('<tr class="cancel"><td>'+(32+i)+'</td>'));
  const msg = sr('Report').textContent;
  assert.ok(msg.includes('Held data · '+(i===2?'clock 34':'no mismatch')));
  assert.ok(msg.includes('Accepted data · '+(i===1||i===4?'clock 35 (A4 → A5)':'no mismatch')));
  assert.ok(msg.includes('Final job · '+(i===1?'clock 35':'no mismatch')));
  assert.ok(msg.includes('C[0,1] = '+(i===1?-1883:-1884)));
  assert.ok(msg.endsWith([0,0,0,3,2][i]+' B'));
}
for (let w=1;w<=16;w++) {
  sr('Width').oninput({target:{value:String(w)}});
  // Each non-word-aligned internal cut forces one extra reference dot.
  let count=154, peak=0;
  for(const height of [4,4,4,2]) for(const width of [4,4,3])
    for(let x=w;x<4*width*height;x+=w) if(x%4) {
      count++;
      peak=Math.max(peak,4-x%4);
    }
  assert.equal(sr('Value').textContent,w+' B');
  assert.equal(sr('Count').textContent,String(count));
  assert.equal(sr('Kept').textContent,'154');
  assert.equal(sr('Full').style,'width:'+100*count/616+'%');
  assert.equal(sr('Carry').style,'width:25%');
  assert.ok(sr('Cost').textContent.includes(peak+' B peak suffix'));
  if(w===3) assert.match(sr('Cost').textContent,/846 model clocks/);
}

const sc = id => nodes['sc'+id];
assert.equal(sc('Cases').children.length,7);
assert.match(sc('Truth').textContent,/C\[0,1\] ↔ C\[3,1\]/);
const intervals = [['0','0','0'],['2','2','2'],['0','0','0'],
                   ['0–2','0','0'],['0–2','2','2'],['2','2','2'],['1–5','1–3','2']];
for (const [i,b] of sc('Cases').children.entries()) {
  b.onclick();
  assert.equal(b['aria-pressed'],'true');
  for(let j=0;j<3;j++) {
    sc('Budget').oninput({target:{value:String(j)}});
    assert.equal(sc('Interval').textContent,'Changed bytes after acceptance · '+intervals[i][j]);
    assert.ok(sc('Cost').textContent.includes('up to '+3*j+' B'));
    const cells = [...sc('Matrices').innerHTML.matchAll(/<td class="([^"]*)">(-?\d+)<\/td>/g)];
    assert.equal(cells.length,48);
    for(let z=0;z<16;z++) {
      const [ref,input,out] = [cells[z],cells[z+16],cells[z+32]];
      assert.equal(input[1].includes('bad'),input[2]!==ref[2]);
      assert.equal(out[1].includes('bad'),out[2]!==ref[2]);
      assert.equal(out[1].includes('changed'),out[2]!==input[2]);
    }
    if (i===4 && j===1) assert.match(sc('Witness').textContent,/C\[0,1\], byte 0 · 5 → 4/);
  }
}

const aw = id => nodes['aw'+id];
assert.equal(aw('Grid').children.length,16);
assert.match(aw('Pair').textContent,/5 ↔ 5/);
assert.match(aw('Outcome').textContent,/39 model clocks · 0 changed bytes/);
assert.match(aw('Rows').innerHTML,/Clock 8 · expected 4, saw 52/);
assert.match(aw('Rows').innerHTML,/92 \/ 120/);
aw('Late').onclick();
assert.match(aw('Example').textContent,/Neither/);
aw('Different').onclick();
assert.match(aw('Example').textContent,/Only the snapshot/);
aw('Equal').onclick();
for (const [width,hits] of [[3,120],[8,92],[16,54]]) {
  aw('Width').onchange({target:{value:String(width)}});
  for(const late of [false,true]) {
    aw(late?'Late':'Early').onclick();
    const found = [0,0,0];
    let invisible=0;
    for(let a=0;a<16;a++) for(let b=a+1;b<16;b++) {
      for(const z of [a,b]) aw('Grid').children[z].onclick();
      assert.deepEqual(aw('Grid').children.flatMap((cell,k)=>cell['aria-pressed']==='true'?[k]:[]),[a,b]);
      const rows = aw('Rows').innerHTML.split('<tr>').slice(1);
      assert.equal(rows.length,3);
      rows.forEach((r,i)=>{
        found[i]+=Number(r.includes('class="hit"'));
        assert.ok(r.includes('<td>'+(late?0:[120,hits,120][i])+' / 120</td>'));
      });
      invisible+=Number(aw('Outcome').textContent.includes('· 0 changed bytes'));
    }
    assert.deepEqual(found,late?[0,0,0]:[120,hits,120]);
    assert.equal(invisible,4);
  }
}

{
  const ui=id=>nodes['lr'+id];
  const cases=vm.runInContext('rotationStudy',ctx);
  assert.equal(ui('Cases').children.length,5);
  assert.equal(ui('Pick').children.length,16);
  assert.match(ui('Step').textContent,/16 \/ 32 · clock 95/);
  const totals=[[2,16,8,16],[2,4,8,16],[2,2,8,16],[2,4,9,16],[4,4,16,16]];
  cases.forEach((run,i)=>{
    ui('Cases').children[i].onclick();
    assert.equal(ui('Cases').children[i]['aria-pressed'],'true');
    assert.equal(ui('Range').max,run.beats.length);
    for(let step=0;step<=run.beats.length;step++){
      ui('Range').oninput({target:{value:String(step)}});
      const rows=ui('Rows').innerHTML.split('<tr>').slice(1);
      assert.equal(rows.length,4);
      rows.forEach((row,k)=>{
        const cells=[...row.matchAll(/<td[^>]*>([^<]+)<\/td>/g)].map(m=>m[1]);
        const count=run.first[k].filter(x=>x && x<=step).length;
        assert.equal(cells.pop(),count+'/16');
        if(step===run.beats.length) assert.equal(count,totals[i][k]);
        assert.deepEqual(cells,Array.from(run.first[k],x=>!x?'–':x>step?'·':String(x)));
      });
      for(let byte=0;byte<16;byte++){
        ui('Pick').onchange({target:{value:String(byte)}});
        const hit=run.first[3][byte];
        assert.ok(ui('Result').textContent.endsWith(hit>step?'Per span pending':
          'Per span at transfer '+hit+' (clock '+run.beats[hit-1][0]+')'));
      }
    }
  });
}

{
  const ui=id=>nodes['sp'+id];
  const data=vm.runInContext('sharedPhaseStudy',ctx);
  assert.equal(ui('Cases').children.length,4);
  assert.equal(ui('Local').textContent,'26 phase bits · 64 / 64 detected');
  assert.equal(ui('Shared').textContent,'3 phase bits · 64 / 64 detected');
  data.forEach((row,i)=>{
    ui('Cases').children[i].onclick();
    assert.equal(ui('Cases').children[i]['aria-pressed'],'true');
    assert.equal(ui('Range').max,row.beats.length);
    for(let t=0;t<=row.beats.length;++t){
      ui('Range').oninput({target:{value:String(t)}});
      row.policies.forEach(({hits,bits},j)=>{
        const visible=Array.from(hits,(n,x)=>n && n<=t?x:-1).filter(x=>x>=0);
        const spans=ui(j?'Right':'Left').innerHTML;
        assert.equal(spans.split('<span ').length-1,hits.length);
        assert.deepEqual([...spans.matchAll(/class="found"[^>]*>(\d+)/g)].map(m=>Number(m[1])),visible);
        assert.equal(ui(j?'Shared':'Local').textContent,bits+' phase bits · '+visible.length+' / '+hits.length+' detected');
      });
    }
  });
  assert.match(ui('Shared').textContent,/2 \/ 16 detected/);
  assert.match(ui('Local').textContent,/9 \/ 16 detected/);
}
