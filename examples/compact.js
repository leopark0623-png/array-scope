'use strict';
const el=id=>document.getElementById(id);
const presets=[
  ['Same pair',0,5,5,'A probe at cell 0 agrees with the original pair. This conclusion depends on repeatability.'],
  ['Switched pair',0,5,10,'All three exact sums match across runs. The added probe points to a different pair. Only the original recording tells us which pair failed first.'],
  ['Fault disappears',0,5,0,'The rerun is clean. Its probe cannot identify the original pair.'],
  ['Changed sums',0,5,3,'The three sums differ. Reject the rerun as a reproduction of the original fault.'],
  ['Three mimic two',1,7,24,'Three omissions on the left imitate two on the right. The original candidate is wrong because the fault exceeds the two-cell assumption.'],
  ['Five disappear',2,31,0,'Five omissions leave the same readings as a clean run. Matching residues cannot certify every register.']
];
let selected=1;
function add(parent,tag,text){
  const item=document.createElement(tag);
  item.textContent=text;
  parent.appendChild(item);
  return item;
}
function render(){
  const t=Number(el('time').value);
  const [,job,a,b,description]=presets[selected];
  const {products,runs}=compactData.cases[job];
  [...el('choices').children].forEach((button,j)=>button.setAttribute('aria-pressed',String(j===selected)));
  el('intro').textContent='At clock 6 the five cells should add ['+products.join(', ')+']. Choose a rerun or try a larger fault.';
  el('clock').textContent='Clock '+t+' / 11 · '+(t===0?'Reset':[3,7].includes(t)?'Hold':'Advance');
  const clean=runs[0].rows[t];
  for(const [j,mask] of [a,b].entries()){
    const {rows,candidate}=runs[mask];
    const row=rows[t],word=row[3];
    const cells=el('cells'+j);
    cells.replaceChildren();
    for(let i=0;i<5;i++){
      const cell=add(cells,'span','Cell '+i);
      add(cell,'b',row[i+4]);
      if(t>=6 && (mask>>i&1)) cell.className='miss';
    }
    el('exact'+j).textContent='Three sums · '+row.slice(0,3).join(' / ');
    el('word'+j).textContent='0x'+word.toString(16).padStart(9,'0');
    // Arithmetic extraction keeps the upper four bits of the 36-bit word.
    const fields=[0,1,2,3].map(d=>Math.floor(word/512**d)%512);
    el('fields'+j).textContent='Residues · '+fields.join(' / ');
    el('fit'+j).textContent=word===clean[3]?'No mismatch':candidate.length?
      'Candidate at clock 6 · '+candidate.join(' + '):'No fit';
  }
  el('verdict').textContent=t<6?'The runs agree up to this clock.':description;
  el('probe').textContent=t<6?'Waiting for the selected edge.':job!==0?
    'Compare the orange cells with the decoder output.':
    'Cell 0 on the rerun '+(runs[b].rows[6][4]===runs[b].rows[5][4]?'did not change.':'changed.')+
    ' This one bit describes the rerun only.';
}
presets.forEach(([label],i)=>{
  add(el('choices'),'button',label).onclick=()=>{selected=i;el('time').value='6';render();};
});
el('time').oninput=render;
el('jump').onclick=()=>{el('time').value='6';render();};
for(const {name,tied,pairs} of compactData.stats){
  const row=add(el('stats'),'tr','');
  add(row,'th',name);
  for(const n of [pairs,pairs-tied,pairs]) add(row,'td',n.toLocaleString('en-US'));
}
render();
