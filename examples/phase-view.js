'use strict';
{
  const get = id=>document.getElementById(id);
  const group = get('phaseInputs'), choices = get('phaseWindows');
  const metrics = {valid:'Valid bits',data:'Operands',sums:'Sums',full:'All CSV fields',phase:'Phase bit'};
  const names = ['Signed','Varying A, zero B','Constant 2 × −3','All zeros'];
  let input = 3, index = 3;
  function add(parent,tag,label) {
    const el = document.createElement(tag);
    el.textContent = label;
    parent.appendChild(el);
    return el;
  }
  function draw(){
    const {trials,totals,samples} = phaseStudy[input];
    const trial = trials[index], middle = trial.window[1];
    [...group.children].forEach((b,i)=>b.setAttribute('aria-pressed',String(i===input)));
    const bars = get('phaseBars');
    bars.replaceChildren();
    for(const [key,name] of Object.entries(metrics)){
      const line = add(bars,'div','');
      add(line,'span',name);
      const gauge = add(line,'meter','');
      gauge.max = trials.length;
      gauge.value = totals[key];
      gauge.setAttribute('aria-label',name+' detected exchanges');
      add(line,'b',totals[key]+' / '+trials.length);
    }
    [...choices.children].forEach((b,i)=>{
      const t = trials[i];
      b.setAttribute('aria-pressed', String(i===index));
      b.textContent = t.window[1].clock+(t.full?'':' ≡');
      b.setAttribute('aria-label','Stream clock '+t.window[1].clock+(t.full?', different CSV':', identical CSV'));
    });
    const early = trial.control==='01';
    get('phaseFinding').textContent = 'Tile '+trial.tile+' · stream '+middle.clock+' · replay '+trial.replay+
      ' · one clock '+(early?'early':'late')+'. '+(trial.full?trial.cells+' PE samples differ.':
      'All '+samples+' PE samples match.')+' The phase bit differs at one clock.';
    const rows = get('phaseRows');
    rows.replaceChildren();
    trial.window.forEach((w,j)=>{
      const tr = add(rows,'tr','');
      const expected = j===0?'Before':trial.control[j-1]==='1'?'Advance':'Hold';
      const observed = j===0?'Before':expected==='Advance'?'Hold':'Advance';
      for(const value of [w.clock,expected,observed,w.expected[4],w.observed[4]]) add(tr,'td',value);
      add(tr,'td',w.bit);
      const actual = add(tr,'td',w.other);
      if(w.bit!==w.other) actual.className='bitChange';
    });
    get('phaseExplain').textContent = 'Requested '+trial.window.map(w=>w.bit).join('')+
      ' · recorded '+trial.window.map(w=>w.other).join('')+
      '. A change between adjacent bits means one advance. The two runs realign at clock '+trial.window[2].clock+'.';
  }
  names.forEach((label,i)=>{
    add(group,'button',label).onclick=()=>{input=i;draw()};
  });
  phaseStudy[0].trials.forEach((_,i)=>{
    add(choices,'button','').onclick=()=>{index=i;draw()};
  });
  draw();
}
