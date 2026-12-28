'use strict';
const el=id=>document.getElementById(id);
const labels=['Two look like one','Hidden triple','Two possible pairs','False location','Hidden quartet'];
const masks=[5,7,5,7,15];
let selected=0,mask=masks[0];
function add(parent,tag,text){
  const child=document.createElement(tag);
  child.textContent=text;
  parent.appendChild(child);
  return child;
}
function render(){
  const clock=Number(el('time').value);
  const {products,runs}=pairData.cases[selected];
  const row=runs[mask].samples[clock];
  const residual=runs[0].samples[clock].slice(0,3).map((x,i)=>x-row[i]);
  const action=clock===0?'Reset':[3,6].includes(clock)?'Hold':'Advance';
  el('clock').textContent='Clock '+clock+' / 9 · '+action;
  [...el('cases').children].forEach((b,i)=>b.setAttribute('aria-pressed',String(selected===i)));
  const omitted=[];
  [...el('cells').children].forEach((b,i)=>{
    const skip=Boolean(mask>>i&1);
    if(skip) omitted.push(i);
    b.setAttribute('aria-pressed',String(skip));
    b.children[0].textContent='Cell '+i+' · '+(products[i]>0?'+':'')+products[i];
    b.children[1].textContent=row[i+3];
    b.children[2].textContent=skip?'Omit':'Keep';
  });
  const options=clock<5?[[],[]]:runs[mask].options;
  for(const width of [2,3]){
    const diff=residual.slice(0,width);
    const fits=options[width-2];
    el('res'+width).textContent='Difference  ('+diff.join(', ')+')';
    el('fit'+width).textContent=!diff.some(Boolean)?'No mismatch':
      fits.length===0?'No fit':fits.length===1?'One candidate':fits.length+' candidates';
    el('options'+width).textContent=fits.length?
      fits.map(g=>g.length===1?'Cell '+g[0]:'Cells '+g.join(' + ')).join('  or  '):
      diff.some(Boolean)?'No single or pair explains this.':'The readings agree.';
  }
  const note=!mask?'All additions are enabled. Both recordings agree with the reference.':
    clock<5?'The fault has not occurred yet. Advance to clock 5.':
    !residual.some(Boolean)?'All three differences vanish despite incorrect registers.':
    !residual[0]&&!residual[1]?'The first two differences vanish. The squared weights expose the error.':
    omitted.length>2?'The injection exceeds the two-cell assumption. Any single or pair shown is a false explanation.':
    options[1].length>1?'Both pairs produce identical readings. Inspect the register trace to tell them apart.':
    options[0].length>1?'The squared weights eliminate the extra explanation.':
    'Both recordings identify the same candidate under the one-or-two-cell assumption.';
  el('note').textContent=note+(clock>5&&mask?' The fault occurred once at clock 5.':'');
}
labels.forEach((label,i)=>{
  add(el('cases'),'button',label).onclick=()=>{
    selected=i;
    mask=masks[i];
    el('time').value='5';
    render();
  };
});
for(let i=0;i<4;i++){
  const button=add(el('cells'),'button','');
  for(const tag of ['span','b','span']) add(button,tag,'');
  button.onclick=()=>{mask^=1<<i;render();};
}
el('jump').onclick=()=>{el('time').value='5';render();};
el('time').oninput=render;
for(const {name,readings} of pairData.stats){
  const row=add(el('stats'),'tr','');
  add(row,'th',name);
  for(const n of [readings[0].unique,readings[1].unique,32640-readings[1].unique])
    add(row,'td',n.toLocaleString('en-US'));
}
render();
