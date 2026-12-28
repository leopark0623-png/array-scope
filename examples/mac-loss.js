'use strict';
const get = id=>document.getElementById(id);
const names = ['Outer product','Zero product','Four cells','Clipped','Depth nine','Wide','Dense'];
function add(parent,tag,text){
  const e=document.createElement(tag);
  e.textContent=text;
  parent.appendChild(e);
  return e;
}
function pressed(button,value){button.setAttribute('aria-pressed',String(value));}
const bits=x=>x.toString(2).padStart(9,'0');
let job, index, skipSum=false;
function word(id,label,value){
  const row=get(id);
  row.replaceChildren();
  add(row,'b',label);
  for(const digit of bits(value)){
    const cell=add(row,'span',digit);
    if(id==='delta' && digit==='1') cell.className='diff';
  }
}
function show(i){
  const {records,p,h,w,k}=macStudy[job];
  index=Math.min(records.length-1,Math.max(0,i));
  const f=records[index], product=f.x*f.y;
  get('trial').max=records.length-1;
  get('trial').value=index;
  get('prev').disabled=index===0;
  get('next').disabled=index===records.length-1;
  pressed(get('mac'),!skipSum);
  pressed(get('sum'),skipSum);
  get('clock').textContent='Clock '+f.t+' · advance '+f.s+' · term '+f.q;
  const grid=get('grid');
  grid.style.gridTemplateColumns='repeat('+w+',1fr)';
  grid.replaceChildren();
  for(let r=0;r<h;r++) for(let c=0;c<w;c++){
    const selected=r===f.r&&c===f.c;
    const b=add(grid,'button',r+','+c);
    b.setAttribute('aria-label','Row '+r+' column '+c);
    pressed(b,selected);
    if(r+c<f.s && f.s<=r+c+k) b.className='live';
    b.onclick=()=>{
      let distance=Infinity,best=0;
      records.forEach((x,j)=>{
        if(x.r===r&&x.c===c&&Math.abs(x.t-f.t)<distance){
          best=j;
          distance=Math.abs(x.t-f.t);
        }
      });
      show(best);
    };
  }
  get('numeric').textContent=f.x+' × '+f.y+' = '+product+' · expected sum '+(f.prior+product)+' · observed '+f.prior;
  const actual=skipSum?f.expected:f.observed, diff=f.expected^actual, id=diff&255;
  word('original','Expected',f.expected);
  word('recorded','Observed',actual);
  word('delta','Difference',diff);
  get('verdict').textContent=diff?'Single omission candidate · index '+id+' → cell ('+Math.floor(id/p)+', '+id%p+')':
    'No counter discrepancy · '+(product?'the sum is still wrong.':'zero leaves the sum unchanged.');
  get('detail').textContent=skipSum?'Both progress signals stay high. The counter advances normally even though the addition is skipped.':
    'Tile OR '+f.plan+' · fixed OR '+f.fixed+'. '+(!f.fixed?'The fixed signal falls to zero.':
      !f.monitored?'The fixed layout does not sample this cell.':
      f.incoming?'Input activity keeps the fixed signal high.':
      f.other+' other monitored cell'+(f.other===1?' keeps':'s keep')+' the fixed signal high.');
  get('guard').textContent=skipSum?'The built-in count checks accept the tile. Compare arithmetic independently.':
    f.guard==='next'?'The built-in check rejects the next product at clock '+f.stop+'.':
    'The built-in check rejects this incomplete tile at retirement.';
}
function select(j){
  job=j;
  [...get('choices').children].forEach((b,i)=>pressed(b,j===i));
  const records=macStudy[j].records;
  show(j===1?records.findIndex(x=>x.r===1&&x.c===2):
       records.findIndex(x=>x.monitored&&!x.incoming&&x.other));
}
get('trial').oninput=()=>show(Number(get('trial').value));
get('prev').onclick=()=>show(index-1);
get('next').onclick=()=>show(index+1);
get('sum').onclick=()=>{skipSum=true;show(index);};
get('mac').onclick=()=>{skipSum=false;show(index);};
const keys=['cases','planned','fixed','sumChanges','signature','neighbor'];
const totals=Object.fromEntries(keys.map(k=>[k,0]));
function line(section,label,n){
  const tr=add(get(section),'tr','');
  add(tr,'th',label);
  for(const key of keys.slice(0,5)) add(tr,'td',n[key]);
}
macStudy.forEach(({records,h,w,k,counts},j)=>{
  if(records.length) add(get('choices'),'button',names[j]).onclick=()=>select(j);
  for(const key of keys) totals[key]+=counts[key];
  line('results',names[j]+' · '+h+' × '+w+' · K '+k,counts);
});
line('totals','All trials',totals);
get('masking').textContent='In '+totals.neighbor+' trials the fixed layout samples the affected cell and no input arrives, yet other monitored cells keep the signal high.';
const collisions=macStudy.find(x=>x.name==='alias').collisions;
collisions.forEach(([n,value,issue],i)=>{
  const b=add(get('multiple'),'button','Omit '+n);
  b.onclick=()=>{
    [...get('multiple').children].forEach((button,j)=>pressed(button,i===j));
    get('collision').textContent='Expected 000000000 · observed '+bits(value)+' · '+(!issue?
      'No discrepancy. Four missing events cancel completely.':issue.row===undefined?
      'Detected. This pattern cannot come from one missing event.':
      'False location. The decoder points to (1, 1), the only cell that actually committed.');
  };
});
get('multiple').children[1].onclick();
select(3);

// The register rows are ground truth for illustration. The Python decoder
// only receives two moments and a clean schedule.
let scenario=2;
function renderMoments(){
  const t=Number(get('momentSlider').value);
  const {rows,issue}=momentStudy[scenario];
  const sample=rows[t], clean=momentStudy[0].rows[t];
  const action={R:'Reset',0:'Hold',1:'Advance'}[sample.action];
  get('momentClock').textContent='Clock '+t+' / 9 · '+action+' · '+sample.step+' advances';
  [...get('momentChoices').children].forEach((b,i)=>pressed(b,i===scenario));
  const table=get('momentRows');
  table.replaceChildren();
  const values=row=>[...row.values,row.total,row.weighted];
  const expected=values(clean),actual=values(sample);
  const difference=expected.map((x,i)=>x-actual[i]);
  for(const [label,data] of [['Expected',expected],['Recorded',actual],['Difference',difference]]){
    const tr=add(table,'tr','');
    add(tr,'th',label);
    data.forEach((x,i)=>{
      const cell=add(tr,'td',x);
      if(data!==expected && difference[i]) cell.className='changed';
    });
  }
  get('momentEvent').textContent='Counter bits · '+bits(sample.word)+' · match';
  const verdict=get('momentVerdict'),reason=get('momentReason');
  if(!issue || t<issue.clock){
    verdict.textContent='Both sums match.';
    reason.textContent=difference.some(Boolean)?
      'Three errors cancel. Their total is 1 − 2 + 1 = 0 and their weighted sum is 0 − 2 + 2 = 0.':
      'All four registers agree with the reference at this clock.';
  }else{
    verdict.textContent='First mismatch at clock '+issue.clock+' · '+
      (issue.col===undefined?'no single omission fits':'candidate cell '+issue.col);
    reason.textContent=issue.col===undefined?
      'The missing +1 and −1 cancel in the total. Position weights leave a difference of −3.':
      'Weighted difference ÷ total difference = '+issue.residual[1]+' ÷ '+issue.residual[0]+
      ' = '+issue.col+'. '+(scenario===4?'Four omissions mimic one missing addition.':
      'The active product at that cell also matches the total difference.');
    if(t>issue.clock) reason.textContent+=' The original discrepancy persists.';
  }
}
momentStudy.forEach(({omitted},i)=>{
  const button=add(get('momentChoices'),'button',i?'Omit '+omitted.join(', '):'Clean');
  button.onclick=()=>{scenario=i;renderMoments();};
});
get('momentSlider').oninput=renderMoments;
renderMoments();
