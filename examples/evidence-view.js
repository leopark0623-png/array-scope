'use strict';
{
  const get = id => document.getElementById(id);
  const modes = ['memory','ingress','corner','either'];
  const labels = ['Memory V/R','Input valid','Corner MAC','Input or corner'];
  const state = {windows:4, signals:1, captures:1, drops:0};
  function controls(key, names) {
    names.forEach((label,i)=>{
      const button = document.createElement('button');
      button.textContent = label;
      button.onclick = ()=>{ state[key]=i; draw(); };
      get('ev'+key).appendChild(button);
    });
  }
  controls('windows',evidenceStudy.map((row,i)=>i===18?'K = 1 · 6':String(row.clock)));
  controls('signals',labels);
  controls('captures',['Phase bit flipped','Hold moved']);
  controls('drops',['Keep both','Hide first','Hide second','Hide both']);
  function draw(){
    for(const [key,selected] of Object.entries(state)){
      [...get('ev'+key).children].forEach((b,i)=>b.setAttribute('aria-pressed',String(i===selected)));
    }
    const row = evidenceStudy[state.windows], mode = modes[state.signals];
    const candidates = mode==='memory' ? [row.memory,row.memory] : row[mode];
    const captured = Array.from(candidates[state.captures], (x,i)=>state.drops & (1<<i) ? '?' : x);
    const possible = candidates.map(values=>captured.every((v,i)=>v==='?' || v===values[i]));
    get('evClocks').textContent = 'K = '+(state.windows===18?1:9)+' · tile '+row.tile+
      ' · replay '+row.replay+'–'+(row.replay+1)+' · stream '+row.clock+'–'+(row.clock+1);
    const body = get('evRows');
    body.replaceChildren();
    for(const [label,values] of [
      ['Requested advance',row.control],['Moved advance',Array.from(row.control).reverse()],
      ['Recorded phase in both cases',row.phase],['If phase bit flipped',candidates[0]],
      ['If hold moved',candidates[1]],['Observed · '+labels[state.signals],captured]]){
      const tr = document.createElement('tr');
      for(const [i,value] of [label,...values].entries()){
        const cell = document.createElement(i?'td':'th');
        cell.textContent = value;
        if(!i) cell.setAttribute('scope','row');
        if(i && label.startsWith('Observed') && value!=='?' && candidates[0][i-1]!==candidates[1][i-1])
          cell.className='decisive';
        tr.appendChild(cell);
      }
      body.appendChild(tr);
    }
    let why = 'The activity moves with the advance.';
    if(mode==='memory') why='The same memory offers and readiness recur across the entire run.';
    else if(state.windows===18) why='The fourth advance falls between the last input and the first corner product.';
    else if(candidates[0]===candidates[1]) why=mode==='corner'?
      'The wave has yet to reach the corner.':'Input has ended, but the mesh is still draining.';
    else if(state.drops===3) why='Both distinguishing activity samples are hidden.';
    const ambiguous = possible.every(Boolean);
    const result = get('evResult');
    result.className=ambiguous?'uncertain':'decided';
    result.textContent = (ambiguous?'Ambiguous · both fit':possible[0]?'Phase bit flipped':'Hold moved')+' — '+why;
  }
  draw();
}
