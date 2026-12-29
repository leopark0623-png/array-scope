const fs=require('node:fs'),vm=require('node:vm'),assert=require('node:assert/strict');
const html=fs.readFileSync('lane-watch.html','utf8');
assert.doesNotMatch(html,/<script src=/);
const nodes={};
for(const [,id] of html.matchAll(/ id="(\w+)"/g)){
  assert.ok(!nodes[id]);nodes[id]={};
}
for(const [,id,opts] of html.matchAll(/<select id="(\w+)">(.+?)<\/select>/g)){
  nodes[id].values=Array.from(opts.matchAll(/<option(?: value="([^"]+)")?>([^<]+)/g),m=>m[1]||m[2]);
  nodes[id].value=nodes[id].values[0];
}
// A range input clamps values to the current bounds on assignment.
let position=0;
Object.defineProperty(nodes.clock,'value',{
  get(){return String(position)},
  set(v){position=Math.max(Number(this.min??0),Math.min(Number(this.max??100),Number(v)))}
});
const code=html.match(/<script>([\s\S]+?)<\/script>/)[1];
vm.runInNewContext(code,{document:{getElementById:id=>nodes[id]}});
const {mode,mask,skew,clock,prev,next,end,pins,rows,exact,runtime,route,fault,origin}=nodes;
assert.match(pins.textContent,/Clock 15 .*Expected \[12, 14\] → consumed \[14, 12\]/);
prev.onclick();
assert.match(pins.textContent,/\[12, …\]/);
end.onclick();
let cases=0,positions=0;
for(const kind of fault.values)for(const m of mode.values)for(const bits of mask.values)for(const s of skew.values){
  fault.value=kind;fault.onchange();
  const whole=kind==='route',probe=kind==='probe';
  mode.value=m;mode.onchange();mask.value=bits;mask.onchange();skew.value=s;skew.onchange();
  const first=m==='serial'?13:12;
  function accept(issue){
    let t=issue+1;
    while(bits[t%bits.length]==='0')t++;
    return t;
  }
  const second=accept(11)+Number(m==='serial');
  if(bits!=='0001')assert.equal(first,second);
  const later=accept(second)+Number(m==='serial'),last=accept(later);
  const pair=[second,s==='0'?later:second];
  assert.equal(Number(clock.min),second);
  assert.equal(Number(clock.max),last);
  assert.equal(exact.className,whole&&s==='0'?'alarm':'');
  assert.ok(runtime.innerHTML.includes('clocks'));
  assert.ok(pins.textContent.endsWith('consumed ['+(whole?[...pair].reverse():pair).join(', ')+']'));
  assert.equal(route.className,whole?'alarm':'');
  assert.equal(runtime.className,probe?'alarm':'');
  assert.ok(origin.textContent.includes(whole?'→ [A1, A0]':'→ [A0, A1]'));
  assert.ok(origin.textContent.endsWith(probe?'→ [2, 1]':'→ [1, 1]'));
  assert.ok(runtime.innerHTML.includes(probe?'3 to 4':'equal 3'));
  assert.ok(end.disabled&&next.disabled);
  clock.value=second;clock.oninput();
  assert.ok(prev.disabled);
  for(let t=second;t<=last;t++){
    assert.equal(Number(clock.value),t);
    assert.ok(rows.innerHTML.includes('class="focus"><td>'+t+'</td>'));
    if(t<last){
      assert.ok(pins.textContent.endsWith('['+pair.map(i=>accept(i)<=t?i:'…').join(', ')+']'));
      assert.ok(!origin.textContent.includes('→'));
      next.onclick();
    }
    positions++;
  }
  cases++;
}
assert.equal(cases,36);
console.log('Mock DOM verified',cases,'replays and',positions,'clock positions');

const {shape,schedule,extension,matrices,evidence,equation,costs}=nodes;
let count=0;
for(const pair of shape.values)for(const rate of schedule.values)for(const ext of extension.values){
  shape.value=pair;shape.onchange();
  schedule.value=rate;schedule.onchange();
  extension.value=ext;extension.onchange();
  const [d,q]=pair.split('/').map(Number),k=d===3?3:2;
  const n=d+1,row=ext==='row',col=ext==='column'||ext==='coded',zero=ext==='zero';
  const pad=ext==='coded'?-d-2:Number(col);
  const expected=[],observed=[];
  for(let i=0;i<n+row;i++)for(let j=0;j<n+(col||zero);j++){
    const a=i===n?1:i+1,b=j===n?pad:-j-1;
    expected.push(k*a*b);
    observed.push(k*a*b+(i===n&&j===d?2*n:i===d&&j===n&&col?-2*n*pad:0));
  }
  const cells=[...matrices.innerHTML.matchAll(/<td class="(\w*)">(-?\d+)(\*?)<\/td>/g)];
  assert.deepEqual(cells.map(m=>Number(m[2])),expected.concat(observed));
  assert.equal(cells.filter(m=>m[1]==='cross').length,2);
  assert.equal(cells.filter(m=>m[1]==='hit'&&m[3]==='*').length,Number(row||col));
  assert.ok(equation.textContent.includes('Term index '+q+' of 0–'+(k-1)));
  assert.ok(equation.textContent.includes('2 input mismatches'));
  assert.equal(evidence.textContent.includes('Only C['),row||col);
  const focus=costs.innerHTML.match(/<tr class="focus">(.+?)<\/tr>/)[1];
  const total=(ext==='bare'?[18,54,34]:[24,67,41])[d-2];
  const missed=ext==='bare'||zero?k:ext==='column'?k-1:0;
  assert.ok(focus.endsWith('<td>'+(total-missed)+' / '+total+'</td>'));
  assert.ok(focus.includes('<td>'+4*expected.length+'</td>'));
  if(d===2&&rate==='fast'){
    assert.ok(focus.includes('<td>'+({bare:89,row:100,column:104,zero:104,coded:104})[ext]+'</td>'));
  }
  count++;
}
assert.equal(count,70);
console.log('Verified',count,'corner comparisons');

const {dimensions,profile,phase,phaseTable,bars,risk,winner}=nodes;
let views=0;
for(const size of dimensions.values)for(const id of profile.values){
  dimensions.value=size;dimensions.onchange();
  profile.value=id;profile.onchange();
  const mask=['101','0001','10001','0110'][id];
  assert.equal(Number(phase.max),mask.length-1);
  assert.equal(Number(phase.value),0);
  const gaps=[],rowTimes=[],colTimes=[];
  for(let i=0;i<mask.length;i++){
    phase.value=i;phase.oninput();
    const bits=mask.slice(i)+mask.slice(0,i);
    const cells=phaseTable.innerHTML.match(/<tr class="focus">(.+?)<\/tr>/)[1];
    const [label,r,c,pick]=[...cells.matchAll(/<td>([^<]+)<\/td>/g)].map(m=>m[1]);
    assert.equal(label,bits);
    assert.equal(pick,+r<+c?'Row':+r>+c?'Column':'Tie');
    assert.ok(winner.innerHTML.includes(pick+' · '+Math.abs(r-c)+' clocks'));
    const ranges=[...bars.innerHTML.matchAll(/<div>(.+?)<\/div>/g)];
    assert.equal(ranges.length,2);
    for(const [n,range] of ranges.entries()){
      const segments=[...range[1].matchAll(/title="(\d+)" style="width:([.\d]+)%"/g)];
      assert.equal(segments.length,14);
      assert.equal(segments.reduce((a,m)=>a+Number(m[1]),0),Number([r,c][n]));
      for(const m of segments)assert.ok(Math.abs(+m[2]-100*m[1]/Math.max(r,c))<1e-8);
    }
    if(size==='2/3'&&id==='2'&&i===0)assert.deepEqual([r,c],['244','262']);
    rowTimes.push(+r);colTimes.push(+c);gaps.push(r-c);views++;
  }
  const a=Math.max(0,...gaps),b=Math.max(0,...gaps.map(g=>-g));
  const pick=a<b?'Row':a>b?'Column':'Tie';
  assert.ok(risk.textContent.includes('· '+pick+'.'));
  assert.ok(risk.textContent.endsWith(a+' / '+b+'.'));
  const x=Math.max(...rowTimes),y=Math.max(...colTimes);
  assert.ok(nodes.deadline.textContent.includes('· '+(x<y?'Row':x>y?'Column':'Tie')+'.'));
  assert.ok(nodes.deadline.textContent.endsWith(x+' / '+y+'.'));
}
assert.equal(views,112);
console.log('Checked',views,'phase choices, timelines and worst-case gaps');
