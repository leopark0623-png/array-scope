'use strict';
const el = id => document.getElementById(id);
const modes = ['none','planned','fixed'];
function positions(h,w,k,mode) {
  const result = new Set();
  if(mode==='planned'){
    for(let d=Math.max(h,w)+k-1;d<h+w-2;d+=k){
      const first=Math.max(1,d-15);
      const r=(h-1-first)%2===1?h-1:h-2;
      result.add(16*r+d-r);
    }
  } else if(mode==='fixed'){
    for(let r=1;r<h;r++) for(let c=1;c<w;c++)
      if((r-Math.max(1,r+c-15))%2===1) result.add(16*r+c);
  }
  return result;
}
function activity(h,w,k,taps){
  const signals = Array.from({length:h+w+k-2},(_,i)=>({
    input:i<Math.max(h,w)+k-1, corner:i>=h+w-2, count:0
  }));
  for(const id of taps){
    const d=Math.floor(id/16)+id%16;
    for(let j=d;j<d+k;j++) signals[j].count++;
  }
  return signals;
}
let mode='planned', h,w,k,taps,signals,edited;
const observed = x=>x.input || x.corner || x.count>0;
function resetPlan(jump){
  [h,w,k]=['rows','cols','depth'].map(id=>{
    el(id+'Out').textContent=el(id).value;
    return Number(el(id).value);
  });
  taps=positions(h,w,k,mode);
  edited=false;
  el('step').max=h+w+k-2;
  if(jump) el('step').value=Math.min(h+w+k-2,Math.max(h,w)+k);
  const grid=el('plane');
  grid.replaceChildren();
  grid.style.gridTemplateColumns='repeat('+w+',minmax(17px,1fr))';
  grid.style.maxWidth=Math.min(355,Math.min(80,Math.floor(340/h))*w+16)+'px';
  for(let r=0;r<h;r++) for(let c=0;c<w;c++){
    const id=16*r+c, b=document.createElement('button');
    b.setAttribute('aria-label','Product tap at row '+r+', column '+c);
    b.onclick=()=>{
      if(!taps.delete(id)) taps.add(id);
      edited=true;
      update();
    };
    grid.appendChild(b);
  }
  update();
}
function update(){
  signals=activity(h,w,k,taps);
  const gap=signals.filter(x=>!x.input&&!x.corner).length;
  const missed=signals.filter(x=>!observed(x)).length;
  el('baseLoss').textContent=gap;
  el('loss').textContent=missed;
  el('tapCount').textContent=taps.size;
  el('jump').disabled=!missed;
  el('restore').disabled=!edited;
  for(const name of modes) el(name).setAttribute('aria-pressed',String(name===mode));
  el('placement').textContent=(edited?'Edited locally. ':'')+(mode==='fixed'?
    'The fixed set has 105 positions across the full mesh. Only positions inside this tile are shown.':
    'The drawing shows only the active rectangle. Edits reset when dimensions or mode change.');
  el('bound').textContent='Each extra cell can cover at most '+k+' advances. Covering '+gap+
    ' silent advances on this tile requires at least '+Math.ceil(gap/k)+' extra taps.';
  draw();
}
function draw(){
  const s=Number(el('step').value), x=signals[s-1];
  el('stepOut').textContent=s+' / '+signals.length;
  el('prev').disabled=s===1;
  el('next').disabled=s===signals.length;
  [...el('plane').children].forEach((b,i)=>{
    const r=Math.floor(i/w), c=i%w, on=taps.has(16*r+c);
    b.className=(s>r+c&&s<=r+c+k?'live ':'')+(i===h*w-1?'corner':'');
    b.setAttribute('aria-pressed',String(on));
    b.textContent=on?'●':'';
  });
  for(const id of ['before','after']){
    const strip=el(id);
    strip.replaceChildren();
    signals.forEach((p,i)=>{
      const covered=id==='before'?p.input||p.corner:observed(p);
      const cell=document.createElement('i');
      cell.className=(covered?'':'miss ')+(i+1===s?'cursor':'');
      cell.title='Advance '+(i+1)+(covered?' observed':' silent');
      strip.appendChild(cell);
    });
  }
  const sources=[];
  if(x.input) sources.push('input');
  if(x.corner) sources.push('corner');
  if(x.count) sources.push(x.count+' extra tap'+(x.count===1?'':'s'));
  el('reading').className=observed(x)?'':'gap';
  el('reading').textContent='Advance '+s+' · '+(sources.length?'Observed by '+sources.join(' + '):'Silent despite progress');
}
function move(s){
  el('step').value=Math.max(1,Math.min(signals.length,s));
  draw();
}
for(const id of ['rows','cols','depth']) el(id).oninput=()=>resetPlan(true);
for(const name of modes) el(name).onclick=()=>{mode=name;resetPlan(false);};
for(const [key,H,W,K] of [['small',3,3,1],['wide',12,8,3],['large',16,16,1]]){
  el(key+'Case').onclick=()=>{
    el('rows').value=H; el('cols').value=W; el('depth').value=K;
    resetPlan(true);
  };
}
el('restore').onclick=()=>resetPlan(false);
el('step').oninput=draw;
el('prev').onclick=()=>move(Number(el('step').value)-1);
el('next').onclick=()=>move(Number(el('step').value)+1);
el('jump').onclick=()=>move(signals.findIndex(x=>!observed(x))+1);
for(const [label,field] of [['Received phase','phase'],['Endpoints','activity'],
                            ['Tile minimum','planned'],['Fixed layout','fixed']]){
  const tr=document.createElement('tr'), th=document.createElement('th');
  th.textContent=label;
  tr.appendChild(th);
  tapRecords.forEach((record,index)=>{
    const td=document.createElement('td');
    const bits=field==='phase'&&index===0?record.phase.slice(0,4)+'0'+record.phase.slice(5):record[field];
    td.innerHTML=bits.slice(0,4)+'<mark>'+bits.slice(4,6)+'</mark>'+bits.slice(6);
    tr.appendChild(td);
  });
  el('evidence').appendChild(tr);
}
resetPlan(true);
