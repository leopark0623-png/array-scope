(() => {
  const el = id => document.getElementById(id);
  const names = ['Head only', 'Both slots'];
  let index=0;
  const diff=([x,y])=>y.finish-x.finish;
  const signed=n=>n>0?'+'+n:String(n);
  const cells=values=>values.map(v=>'<td>'+v+'</td>').join('');

  function ledger(run, i) {
    const body=run.rows.map(([seq,id,t,g,d,r,stale])=>{
      const cross=portPhase.resets.some(k=>t<k && k<=g);
      const cls=(stale?'cancel':'')+(cross?' cross':'');
      return '<tr class="'+cls+'"><th scope="row">'+seq+'</th>'+
        cells([id,t,g,d,r,stale?'Cancelled':'Live'])+'</tr>';
    }).join('');
    return '<div class="scroll" tabindex="0"><table><caption>'+names[i]+
      '</caption><thead><tr><th>Word</th><th>ID</th><th>Issue</th><th>Grant</th>'+
      '<th>Due</th><th>Back</th><th>State</th></tr></thead><tbody>'+body+'</tbody></table></div>';
  }

  function draw() {
    const group=portPhase.groups[el('timing').selectedIndex];
    const delta=group.cases.map(diff);
    const runs=group.cases[index], a=index%8, b=Math.floor(index/8);
    let grid='<thead><tr><th>Return ↓</th>';
    for(let i=0;i<8;i++) grid+='<th scope="col">'+i+'</th>';
    grid+='</tr></thead><tbody>';
    for(let y=0;y<5;y++) {
      grid+='<tr><th scope="row">'+y+'</th>';
      for(let x=0;x<8;x++) {
        const n=8*y+x, d=delta[n], cls=d<0?'fast':d>0?'slow':'tie';
        grid+='<td><button type="button" class="'+cls+'" data-n="'+n+
          '" aria-pressed="'+(index===n)+'" aria-label="Request '+x+', return '+y+
          ', difference '+signed(d)+' clocks">'+signed(d)+'</button></td>';
      }
      grid+='</tr>';
    }
    el('matrix').innerHTML=grid+'</tbody>';
    el('totals').textContent='Both slots finish earlier in '+delta.filter(d=>d<0).length+
      ' cases, tie in '+delta.filter(d=>!d).length+' and finish later in '+delta.filter(d=>d>0).length+'.';
    el('selection').textContent='Request phase '+a+' · Return phase '+b;
    el('result').textContent=runs[0].finish+' → '+runs[1].finish+' clocks · '+
      (delta[index]===0?'same finish':Math.abs(delta[index])+' clocks '+(delta[index]<0?'earlier':'later')+' with both slots');
    el('stats').innerHTML=runs.map((run,i)=>'<tr><th scope="row">'+names[i]+'</th>'+
      cells([run.rows.length,...run.costs,run.publish,run.finish])+'</tr>').join('');
    const explanation=[
      'Both retry word 1 at 216. The second reader already has word 2, so it delivers that word at 335 instead of 349.',
      'Both issue at 211 and reset at 215 before the grant at 217. The first reader retries at 221. The second has no free ID until 276.'
    ];
    el('why').textContent=group===portPhase.groups[0] && index<2 ? explanation[index] :
      'Delivery edges for words 0 to 3. '+runs.map((r,i)=>names[i]+' — '+r.delivered.join(', ')).join('. ')+'.';
    el('resets').textContent='Scheduled resets at '+portPhase.resets.join(', ')+'. Resets after completion have no effect.';
    el('ledger').innerHTML=runs.map(ledger).join('');
  }
  el('matrix').onclick=e=>{
    if(e.target.dataset.n===undefined) return;
    index=Number(e.target.dataset.n);
    draw();
    el('matrix').querySelector('[data-n="'+index+'"]').focus();
  };
  el('timing').onchange=draw;
  el('flip').onclick=()=>{
    el('timing').selectedIndex=0;
    index=index===0?1:0;
    draw();
  };
  draw();
})();
