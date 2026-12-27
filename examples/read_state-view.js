'use strict';
(()=>{
  const el=id=>document.getElementById('rs'+id);
  const navy='#12374e',teal='#006b63',orange='#bd582b',muted='#465f70';
  const label=(x,y,s,size=15,color=navy,bold=500,anchor='start')=>
    `<text x="${x}" y="${y}" font-size="${size}" fill="${color}" font-weight="${bold}" text-anchor="${anchor}">${s}</text>`;
  const rect=(x,y,w,h,c)=>`<rect x="${x}" y="${y}" width="${w}" height="${h}" fill="${c}"/>`;
  const current=()=>readStateCases[el('Case').value];
  const reg=([busy,tag,x,y])=>(busy?'waiting':'idle')+'  /  '+(tag<0?'—':'tag '+tag+'  /  ['+x+', '+y+']');
  function draw(){
    const r=current(), t=Number(el('Edge').value);
    const [,clean,bad]=r.changes.filter(row=>row[0]<=t).at(-1);
    const diff=reg(clean)!==reg(bad);
    const step=662/r.events.length, pos=i=>180+i*step;
    const title=r.slots+' slot-clocks over '+r.union+' distinct clocks';
    let s=`<svg xmlns="http://www.w3.org/2000/svg" width="880" height="370" viewBox="0 0 880 370" role="img" aria-label="${title}" font-family="DejaVu Sans, sans-serif">`;
    s+=rect(0,0,880,370,'#f1f6f6')+label(24,36,title,23,navy,700);
    s+=label(24,67,'Read pending',15,teal,700)+label(166,67,'Cancelled',15,orange,700)+
       label(302,67,'Reset edges '+r.resets.join(', '),15,muted)+label(842,67,'Peak '+r.peak+' reads',15,navy,700,'end');
    for(let i=0;i<=4;i++){
      const edge=Math.round(i*(r.events.length-1)/4);
      s+=label(pos(edge+.5),98,edge,13,muted,500,'middle');
    }
    r.reads.forEach(([tag,start,end,gen,finish],i)=>{
      const y=111+i*39;
      const cut=gen===finish?end+1:r.resets[gen];
      s+=label(24,y+17,'Tag '+tag+'  ·  '+(end-start)+' clocks',15,navy,700)+rect(180,y,662,22,'#dae5e8');
      s+=rect(pos(start+1),y,(cut-start-1)*step,22,teal);
      if(cut<=end)s+=rect(pos(cut),y,(end+1-cut)*step,22,orange);
    });
    const bottom=111+r.reads.length*39-9;
    for(const edge of r.resets)s+=`<path d="M${pos(edge+.5)} 104 V${bottom}" stroke="#563459" stroke-width="2" stroke-dasharray="4 3"/>`;
    s+=rect(pos(t+.5)-1.5,104,3,bottom-104,navy);
    s+=label(24,248,'Before edge '+t+'  ·  '+(diff?'Registers differ':'Registers agree'),18,diff?'#9e391a':teal,700);
    s+=label(24,281,'Reference',15,muted)+label(180,281,reg(clean),16,navy,700);
    s+=label(24,310,'Injected fault',15,muted)+label(180,310,reg(bad),16,diff?'#9e391a':navy,700);
    s+=label(24,347,'Published output in both runs  ['+r.output+']',16,navy,700)+
       label(842,347,r.alarm?'First mismatch at '+r.alarm[0]:'No mismatch',16,navy,700,'end');
    el('Chart').innerHTML=s+'</svg>';
    el('Number').textContent=t+' / '+(r.events.length-1);
    const replies=r.reads.filter(row=>row[2]===t);
    const booked=r.bookings.some(row=>row[0]===t);
    const actions={X:'Reset wins',J:'Wait for a live read',R:'Issue read',W:'Issue store',
      G:'Fetch job descriptor',Z:'Drain pending requests',I:'Install job',M:'Merge partial sums',
      A:'Fetch left operand',B:'Fetch right operand',T:'Advance mesh',C:'Stage output',V:'Publish'};
    el('State').textContent=(actions[r.events[t]]||r.events[t])+'. '+
      (booked?'Descriptor takes the return lane. ':'')+
      (replies.length?'Tag '+replies[0][0]+(replies[0][3]===replies[0][4]?' returns. ':' returns cancelled. '):'')+
      'Reference '+reg(clean)+'. Fault '+reg(bad)+'.';
    const count=c=>r.timeline.split(c).length-1;
    el('Counts').textContent='Distinct clocks by activity · final job waits '+count('J')+
      ' · discarded job waits '+count('D')+' · reset '+count('X')+' · drain '+count('Z')+
      ' · other activity with stale reads '+count('S')+'.';
    el('CLI').textContent='python3 -B examples/read_state.py --case '+el('Case').value;
  }
  function select(){
    const r=current();
    el('Edge').max=String(r.events.length-1);
    el('Edge').value=String(r.alarm?r.alarm[0]:r.resets[0]);
    el('Jump').disabled=!r.alarm;
    draw();
  }
  el('Edge').oninput=draw;
  el('Case').onchange=select;
  el('Jump').onclick=select;
  select();
})();
