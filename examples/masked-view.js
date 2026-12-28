'use strict';
{
  const $ = id => document.getElementById(id);
  const study = maskedStudy;
  let index, frames, step, cell, mask;
  const active = [0,1,3,4];
  const coord = p => Math.floor(p/3)+','+p%3;
  const sign = n => n>0?'+'+n:String(n);
  function sums(f){
    const ref = f[3][cell];
    return [ref[4],(f[4][cell]||ref)[4]];
  }
  function plot(){
    const points = frames.map(sums);
    const low = Math.min(0,...points.flat()), high = Math.max(1,...points.flat());
    const x = i => 59+416*i/(frames.length-1);
    const y = v => 174-150*(v-low)/(high-low);
    let html = '';
    for(const v of new Set([low,0,high])){
      html+='<path stroke="#cedbd8" d="M59 '+y(v)+'H475"/>';
      if(v!==0 || (y(0)-24>16 && 174-y(0)>16))
        html+='<text fill="#365661" font-size="14" x="51" y="'+(y(v)+5)+'" text-anchor="end">'+v+'</text>';
    }
    points.forEach((p,i)=>{
      html+='<text fill="#365661" text-anchor="middle" x="'+x(i)+'" y="201" font-size="14">'+i+'</text>';
    });
    html+='<path stroke="#143844" d="M'+x(step)+' 12V183"/>';
    ['#006a62','#bc4b15'].forEach((color,j)=>{
      const d=points.map((p,i)=>i?'H'+x(i)+'V'+y(p[j]):'M59 '+y(p[j])).join('');
      html+='<path d="'+d+'" stroke="'+color+'" fill="none" stroke-width="'+(j?3:5)+'" stroke-dasharray="'+(j?'6 5':'none')+'"/>';
      html+='<circle cx="'+x(step)+'" cy="'+y(points[step][j])+'" r="'+(j?4:7)+'" fill="'+color+'"/>';
    });
    $('chart').innerHTML = html;
  }
  function show(t){
    step = Math.max(0,Math.min(frames.length-1,t));
    $('seek').value = step;
    const f = frames[step], [a,b] = sums(f);
    const control = {R:'Reset',0:'Hold',1:'Advance'}[f[1]];
    const orig = index===0;
    const source = orig?' · replay '+study.clocks[step]+(step?' · stream '+study.absolute[step]:' · no stream edge'):' · isolated probe';
    $('time').textContent = control+' · local clock '+step+source;
    Array.from($('mesh').children).forEach((el,p)=>{
      const delta = f[4][p]?f[4][p][4]-f[3][p][4]:0;
      el.innerHTML='<span>PE '+coord(p)+'</span>'+(el.disabled?'off':sign(delta));
      el.className = delta?'bad':'';
      el.setAttribute('aria-pressed',String(p===cell));
    });
    $('info').textContent='PE ('+coord(cell)+') · reference '+a+' · observed '+b+' · difference '+sign(b-a);
    $('info').className=a===b?'':'bad';
    $('why').textContent=[
      'At stream clock 100, PE (0,0) starts at 4. The A byte −128 arrived at clock 66 and the cached B byte 2 at clock 21. The faulty multiply gives 4 + 128 × 2 = 260 instead of 4 − 128 × 2 = −252. Step once to see the hold.',
      'The first two selected products cancel the difference at PE (0,0). Go to the final edge. Three other sums still disagree.',
      'In six local edges including reset, the first fault reappears and every final sum matches. The faulty multiply adds 256 times the B value to the error whenever A is negative.'
    ][index];
    plot();
  }
  function choose(i){
    index=i;
    const trial=study.variants[i].trial;
    frames=trial.frames;
    cell=0;
    $('seek').max=frames.length-1;
    Array.from($('views').children).forEach((b,j)=>b.setAttribute('aria-pressed',String(i===j)));
    show(trial.first.clock);
    subset(study.variants[i].terms.reduce((m,k)=>m|(1<<k),0));
  }
  function subset(m){
    mask=m;
    const terms=[];
    Array.from($('terms').children).forEach((b,k)=>{
      const on=!!(mask&(1<<k));
      if(on) terms.push(k);
      b.setAttribute('aria-pressed',String(on));
    });
    $('question').textContent='Depth indices '+terms.join(', ')+' · final sum differences';
    const errors=study.residuals[mask], n=errors.filter(Boolean).length;
    $('errors').innerHTML=errors.map((v,i)=>'<div class="'+(v?'bad':'')+'">PE ('+coord(active[i])+') &nbsp; '+sign(v)+'</div>').join('');
    $('verdict').className=n?'bad':'';
    $('verdict').textContent=n?(4-n)+' of 4 final sums match. '+(errors[0]?'The first cell still differs.':'The first cell alone would give a false pass.'):
      'All 4 sums match despite the earlier error.'+(terms.length===3?' This is the shortest ordered subset.':'');
  }
  for(let i=0;i<9;i++){
    const b=document.createElement('button');
    b.disabled=!active.includes(i);
    b.onclick=()=>{if(!b.disabled){cell=i;show(step)}};
    $('mesh').appendChild(b);
    const term=document.createElement('button');
    term.textContent=String(i);
    term.disabled=i===1;
    term.onclick=()=>{if(!term.disabled) subset(mask^(1<<i))};
    $('terms').appendChild(term);
  }
  Array.from($('views').children).forEach((b,i)=>b.onclick=()=>choose(i));
  $('seek').oninput=e=>show(Number(e.target.value));
  $('first').onclick=()=>{cell=0;show(study.variants[index].trial.first.clock)};
  $('prev').onclick=()=>show(step-1);
  $('next').onclick=()=>show(step+1);
  $('last').onclick=()=>show(frames.length-1);
  $('pair').onclick=()=>subset(6);
  $('three').onclick=()=>subset(82);
  $('all').onclick=()=>subset(511);
  choose(0);
}
