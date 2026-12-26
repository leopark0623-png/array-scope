'use strict';
const el = id => document.getElementById(id);
const {single, pairs} = resetOrigin;
const n = single.length;
const pair = (a,b) => pairs[a*(2*n-a-1)/2 + b-a-1];
const modes = ['Latest','Partial','Two resets'];
const options = (lo,hi) => Array.from({length:hi-lo},(_,i)=>'<option>'+ (lo+i) +'</option>').join('');

function analyze(a,b) {
  const [first,origin,latest] = pair(a,b);
  const left = single[a][0]>=0, right = single[b][0]>=0;
  const kind = first<0 ? (left || right ? 'mask':'clean') : (left || right ? 'hit':'pair');
  const needed = first<0 ? [] : [a,b].filter(t=>t===a ? !right : !left);
  const active = [a,b].filter(t=>t<=first);
  const policies = [[latest],[origin],active].map((pins,i)=>{
    const start = Math.max(0,first-(i===2 ? 2:3));
    // For this sweep the partial pin was checked against the model witness
    // on every failure. Saved clocks include reset rows in the rolling area.
    const saved = active.filter(t=>pins.includes(t) || t>=start);
    return {saved,start,found:saved.includes(origin),complete:needed.every(t=>saved.includes(t))};
  });
  return {first,origin,kind,needed,policies};
}

function plot() {
  let hits=0, relevant=0;
  const counts = modes.map(()=>[0,0]);
  for(let a=0;a<n;a++) for(let b=a+1;b<n;b++) {
    const r = analyze(a,b);
    if(r.first<0) continue;
    ++hits;
    if(r.needed.length) ++relevant;
    r.policies.forEach((p,i)=>{
      counts[i][0] += Number(p.found);
      counts[i][1] += Number(r.needed.length>0 && p.complete);
    });
  }
  const text = (x,y,s,size=16,color='#143748',weight=500) =>
    `<text x="${x}" y="${y}" font-size="${size}" fill="${color}" font-weight="${weight}">${s}</text>`;
  const bar = (x,y,value,max,color) =>
    `<rect x="${x}" y="${y}" width="180" height="21" rx="3" fill="#dce6eb"/>
    <rect x="${x}" y="${y}" width="${180*value/max}" height="21" rx="3" fill="${color}"/>`+
    text(x+190,y+16,value+' / '+max,15);
  return `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 840 304" width="840" height="304"
    font-family="DejaVu Sans, sans-serif" role="img" aria-label="Reset recovery across three five-slot strategies">
    <rect width="840" height="304" fill="#f4f8fa" rx="12"/>
    ${text(24,34,'ARRAYSCOPE    /    SIMULATED BYTE SINK     •     4,186 RESET PAIRS',14,'#00675d',700)}
    ${text(24,72,'Five slots, two different debugging questions',26,'#123449',700)}
    ${text(24,113,'Policy',16,'#143748',700)}
    ${text(172,113,'First skipped clear saved',16,'#295e9a',700)}
    ${text(494,113,'All necessary resets saved',16,'#00675d',700)}
    ${modes.map((m,i)=>text(24,150+42*i,m,17)+bar(172,134+42*i,counts[i][0],hits,'#396da6')+
      bar(494,134+42*i,counts[i][1],relevant,'#007568')).join('')}
    ${text(24,278,'Reserving two reset slots shortens the rolling window from four clocks to three.',16)}
    </svg>`;
}

const cell = v=>v<0 ? '—' : String(v);
function row(label,[first,origin,,bytes]) {
  return `<tr><th>${label}</th><td>${cell(origin)}</td><td>${bytes}</td><td>${first<0?'Match':first}</td></tr>`;
}
function show(a,b) {
  el('a').value=String(a);
  el('b').innerHTML=options(a+1,n);
  el('b').value=String(b);
  const {first,origin,kind,needed,policies} = analyze(a,b);
  const verdict = {mask:'The pair hides a failure',clean:'All runs match',pair:'Only the pair fails',hit:'A single reset also fails'};
  el('summary').textContent=verdict[kind];
  el('runs').innerHTML=row('Neither',[-1,-1,-1,0])+row(a,single[a])+row(b,single[b])+row(a+' + '+b,pair(a,b));
  el('story').textContent=first<0 ? 'No mismatch in the paired run.' :
    'The offset first survives reset at '+origin+'. '+(needed.length ?
      'Removing any of these resets eliminates the failure: '+needed.join(', ')+'.' :
      'Removing either reset still leaves a failing run.');
  el('command').textContent='python3 -B examples/reset_origin.py --case '+a+' '+b;
  el('pins').textContent=first<0 ? 'No trigger. No history is returned.' :
    'Reset-to-error delay · '+(first-origin)+' clocks. A reset after the trigger cannot enter the capture.';
  el('policies').innerHTML=first<0 ? '' : policies.map((p,i)=>
    `<tr><th>${modes[i]}</th><td>${p.saved.join(', ')}</td><td>${p.start}–${first}</td><td>${p.found?'Yes':'No'}</td></tr>`).join('');
  let strip='';
  for(let t=a+1;t<n;t++){
    const type=analyze(a,t).kind;
    strip+=`<button class="${type}" aria-label="Clock ${t}. ${verdict[type]}" aria-pressed="${b===t}" data-edge="${t}">${t}</button>`;
  }
  el('strip').innerHTML=strip;
}
el('strip').onclick = e=>{
  if(e.target.dataset.edge) {
    show(Number(el('a').value),Number(e.target.dataset.edge));
    el('strip').querySelector('[aria-pressed="true"]').focus();
  }
};
el('a').innerHTML=options(0,n-1);
el('a').onchange=el('b').onchange=()=>{
  const a=Number(el('a').value);
  show(a,Math.max(a+1,Number(el('b').value)));
};
el('joint').onclick=()=>show(6,39);
el('masked').onclick=()=>show(6,12);
el('delayed').onclick=()=>show(12,16);
el('plot').innerHTML=plot();
el('delayed').onclick();
