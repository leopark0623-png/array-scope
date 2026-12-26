'use strict';
(() => {
  const el = id => document.getElementById(id);
  const clock = el('clock'), scenario = el('scenario');
  let group, events, focus;
  const navy='#153346', teal='#00766d', rust='#b54517';

  function plot() {
    const {runs} = group;
    const max = Math.ceil(Math.max(...runs.map(r=>r.joint))/50)*50;
    const delta = runs[2].joint-runs[0].joint;
    const title = 'One to four slots · '+Math.abs(delta)+' clocks '+(delta>0?'later':'earlier');
    let s = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 840 410" role="img" aria-label="'+title+'">'+
      '<rect width="840" height="410" rx="14" fill="#f1f6f7"/><g font-family="system-ui,sans-serif">';
    function label(x,y,text,size=15,color=navy,weight=500,anchor='start') {
      s += `<text x="${x}" y="${y}" font-size="${size}" fill="${color}" font-weight="${weight}" text-anchor="${anchor}">${text}</text>`;
    }
    label(24,37,title,24,navy,700);
    label(815,35,'ARRAYSCOPE  /  MODEL',13,navy,700,'end');
    label(24,70,'Slots');
    label(96,70,'Matrix ready',15,teal,700);
    label(227,70,'Peer drained',15,rust,700);
    label(667,70,'Overall',15,navy,700,'end');
    label(815,70,'Slot-clocks',15,navy,700,'end');
    runs.forEach((r,i)=>{
      const y=87+i*68;
      s+=`<rect x="16" y="${y}" width="808" height="59" rx="7" fill="white"/>`;
      label(41,y+37,r.depth,21,navy,700,'middle');
      for (const [j,n] of [r.matrix,r.peer].entries()) {
        const w=440*n/max, cy=y+9+23*j, c=j?rust:teal;
        s+=`<rect x="96" y="${cy}" width="${w}" height="17" fill="${c}" rx="3"/>`;
        label(104+w,cy+14,n,15,c,700);
      }
      label(667,y+37,r.joint,21,navy,700,'end');
      label(815,y+37,r.slotClocks,18,navy,600,'end');
    });
    label(24,387,runs[0].rows.length+' synthetic reads · Common scale from 0 to '+max+' clocks · Overall includes trace drain',15);
    return s+'</g></svg>';
  }

  function inspect() {
    const t=Number(clock.value);
    el('edge').textContent=t+(group.resets.includes(t)?' · trace reset':'');
    el('prev').disabled=t===0;
    el('next').disabled=t===Number(clock.max);
    el('ports').textContent=['Request','Return','Peer sink'].map((k,i)=>
      k+(t%group.periods[i]===group.phases[i]?' open':' closed')).join(' · ');
    const detail=[];
    el('rows').innerHTML=group.runs.map(r=>{
      if (t>=r.joint) return `<tr><th>${r.depth}</th><td colspan="6">Finished</td></tr>`;
      const port=(col,other)=>{
        const p=r.rows.findIndex(row=>row[col]===t);
        const tr=r.reads.find(row=>row[other]===t);
        return p>=0?'P'+p:tr?'T'+tr[0]+(other===5 && tr[6]?' stale':''):'—';
      };
      const n=r.rows.findIndex(([g,b,a])=>b<=t && t<=a);
      const sink=n<0?'—':'P'+n+(r.rows[n][2]===t?' accepted':' held');
      const count=i=>r.rows.filter(row=>row[i]<=t && t<row[2]).length;
      if (r.depth===1 || r.depth===4) {
        const pending=r.reads.find(row=>row[2]<=t && t<row[3]);
        if (pending) detail.push('Depth '+r.depth+' · T'+pending[0]+' waits until '+pending[3]+'.');
        if(r.delivered.includes(t)) detail.push('Depth '+r.depth+' · trace word accepted.');
        if(n>=0) detail.push('Depth '+r.depth+' · P'+n+' carries 0x'+(0xa50000ff+255*n).toString(16)+'.');
      }
      const state=t>=r.matrix?'Ready':r.holds.some(([a,b])=>a<=t && t<b)?'Held':'Running';
      const fields=[port(0,3),port(1,5),sink,state,count(0)+' / '+r.depth,count(1)];
      return '<tr><th>'+r.depth+'</th>'+fields.map(x=>'<td>'+x+'</td>').join('')+'</tr>';
    }).join('');
    el('detail').textContent=detail.join(' ') || 'Compare the outstanding reads at depths 1 and 4.';
  }

  function jump(t) { clock.value=t; inspect(); }
  function select() {
    const first=scenario.value==='contest';
    const preset=peerWindowData[scenario.value], control=el('ring').value==='2';
    group={...preset,runs:control?preset.control:preset.runs};
    focus=first?150:234;
    el('swap').textContent=first?'Compare 20 reads':'Compare 12 reads';
    el('chart').innerHTML=plot();
    el('story').textContent=control?(first?
      'A second trace word changes the retry schedule. Both matrices now finish in 306 clocks. Four peer slots save nine clocks overall.':
      'With two trace words both matrices finish in 312 clocks. The last trace transfer sets the overall time at depth four.'):first?
      'At edge 150, P10 wins the request slot at depth four. Trace retry T1 waits until 160. The one-word ring delays the matrix, even though the peer saves 112 clocks.':
      'At edge 234 the peer takes the return slot at depth four. The matrix loses 21 clocks, yet overlapping reads cuts the total by 304. Eight slots hold more reservations for the same finish.';
    const [a,b,c]=group.counts;
    el('sweep').textContent=control?'This control adds one 32-bit trace word. Switch to one word for the phase sweep.':'All '+(a+b+c)+' phase combinations, four slots versus one · '+a+' earlier, '+b+' tied, '+c+' later. Each pair uses the same channel and sink calendars.';
    clock.max=Math.max(...group.runs.map(r=>r.joint))-1;
    const dates=new Set([0, Number(clock.max),...group.resets]);
    for(const r of group.runs) {
      for(const t of [...r.rows.flat(),...r.reads.flatMap(v=>v.slice(2,4).concat(v[5])),
                       ...r.holds.flat(),...r.delivered,r.matrix-1,r.joint-1]) dates.add(t);
    }
    events=[...dates].sort((a,b)=>a-b);
    jump(focus);
  }
  el('prev').onclick=()=>jump([...events].reverse().find(t=>t<+clock.value)??0);
  el('next').onclick=()=>jump(events.find(t=>t>+clock.value)??+clock.max);
  el('focusEdge').onclick=()=>jump(focus);
  el('swap').onclick=()=>{ scenario.value=scenario.value==='contest'?'overlap':'contest'; select(); };
  clock.oninput=inspect;
  el('ring').onchange=select;
  scenario.onchange=select;
  select();
})();
