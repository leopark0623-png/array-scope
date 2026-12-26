'use strict';
(() => {
  const el=id=>document.getElementById(id);
  const clock=el('clock'), select=el('scenario');
  const labels=['Ordered','Earliest due','Oldest ready'];
  const ink='#143448', orange='#b94619', teal='#00766b', gray='#9cb4bf';
  let group, focus, events;

  function plot(t) {
    const {runs}=group;
    let first=0;
    while(first+4<runs[0].reads.length && runs.every(r=>r.reads[first+3][4]<t)) first+=4;
    const begin=Math.min(t,...runs.map(r=>r.reads[first][0]));
    const end=Math.max(t,...runs.map(r=>r.reads[first+3][4]));
    const lo=Math.max(0,Math.floor((begin-4)/10)*10), hi=Math.ceil((end+4)/10)*10;
    const x=n=>182+620*(n-lo)/(hi-lo);
    const title='Read lifetimes · P'+first+' to P'+(first+3);
    let svg='<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 840 548" role="img" aria-label="'+title+'">'+
      '<rect width="840" height="548" rx="14" fill="#f1f6f7"/><g font-family="system-ui,sans-serif">';
    function text(x,y,s,size=14,color=ink,weight=500,anchor='start') {
      svg+='<text x="'+x+'" y="'+y+'" font-size="'+size+'" font-weight="'+weight+'" fill="'+color+'" text-anchor="'+anchor+'">'+s+'</text>';
    }
    function line(x,y,u,v,color,width=1) {
      svg+='<line x1="'+x+'" y1="'+y+'" x2="'+u+'" y2="'+v+'" stroke="'+color+'" stroke-width="'+width+'"/>';
    }
    text(20,34,title,22,ink,700);
    text(814,33,'ARRAYSCOPE  /  EDGE '+t,14,ink,700,'end');
    ['In memory','Due, awaiting port','Buffered'].forEach((s,i)=>{
      const a=[24,180,390][i];
      line(a,60,a+27,60,[gray,orange,teal][i],9);
      text(a+36,65,s);
    });
    text(812,65,'◆  Return     |  Sink acceptance',14,ink,600,'end');
    for(let i=0;i<3;i++) {
      const y=93+138*i, r=runs[i];
      svg+='<rect x="12" y="'+y+'" width="816" height="130" rx="7" fill="white"/>';
      text(23,y+35,labels[i],16,ink,700);
      text(23,y+65,r.joint+' clocks',16,ink,600);
      text(23,y+85,'overall',13);
      r.reads.slice(first,first+4).forEach(([g,d,o,b,a],j)=>{
        const cy=y+25+j*27;
        text(167,cy+5,'P'+(first+j),14,ink,600,'end');
        line(x(lo),cy,x(hi),cy,'#e2eced');
        line(x(g),cy,x(d),cy,gray,10);
        line(x(d),cy,x(b),cy,orange,10);
        line(x(b),cy,x(a),cy,teal,10);
        svg+='<path d="M'+x(b)+' '+(cy-6)+'l6 6 -6 6 -6 -6Z" fill="'+ink+'"/>';
        line(x(a),cy-9,x(a),cy+9,ink,2);
      });
    }
    for(let n=lo;n<=hi;n+=10*Math.ceil((hi-lo)/100)) text(x(n),526,n,13,ink,500,'middle');
    text(24,526,'Clock edge');
    svg+='<path d="M'+x(t)+' 85V501" stroke="#7945af" stroke-dasharray="5 3" stroke-width="2"/>';
    return svg+'</g></svg>';
  }

  const row=(name,cells)=>'<tr><th>'+name+'</th>'+cells.map(c=>'<td>'+c+'</td>').join('')+'</tr>';
  function update() {
    const t=+clock.value;
    el('edge').textContent='Edge '+t+(group.resets.includes(t)?' · trace reset':'');
    el('prev').disabled=t===0;
    el('next').disabled=t===+clock.max;
    el('chart').innerHTML=plot(t);
    el('detail').textContent=['Request','Return','Peer sink'].map((name,i)=>
      name+(t%group.periods[i]===group.phases[i]?' open':' closed')).join(' · ');
    el('rows').innerHTML=group.runs.map((r,i)=>{
      if(t>=r.joint) return row(labels[i],['Finished','—','—','—']);
      const p=r.reads.findIndex(v=>v[2]<=t && t<=v[3]);
      const tr=r.trace.find(v=>v[5]===t);
      const winner=tr?'T'+tr[0]+(tr[6]?' stale':''):p>=0 && r.reads[p][3]===t?'P'+p:'—';
      const head=r.reads.findIndex(v=>v[4]>=t);
      const sink=head<0 || r.reads[head][3]>t?'—':'P'+head+(r.reads[head][4]===t?' accepted':' held');
      const queue=r.reads.map((v,n)=>v[3]<=t && v[4]>t?'P'+n:'').filter(Boolean);
      return row(labels[i],[p<0?'—':'P'+p,winner,sink,queue.join(', ')||'—']);
    }).join('');
  }
  function jump(t){ clock.value=t; update(); }
  function load(){
    const race=select.value==='reset';
    group=peerOrderData[select.value];
    const reuse=select.value==='reuse';
    focus=race?65:reuse?69:66;
    el('story').textContent=reuse?
      'At 69, oldest ready returns P2 while earliest due returns P5. P2 frees a slot for P6 at 70. The trace retry waits until 75, delaying the matrix even though the peer finishes earlier.':race?
      'At 65, ordered returns give P0 the port. Reset at 68 cancels T1 before its return at 71. With overtaking, T1 returns at 65 and survives reset.':
      'P0 matures at 48. P2 already owns the offer until 54. At 66, earliest due returns P3 while oldest ready returns P0 and unblocks the sink.';
    const dates=new Set([0,...group.resets]);
    for(const r of group.runs) {
      for(const n of [...r.reads.flat(),...r.trace.map(v=>v[5]),r.matrix-1,r.joint-1]) dates.add(n);
    }
    events=[...dates].sort((a,b)=>a-b);
    clock.max=events[events.length-1];
    el('summary').innerHTML=group.runs.map((r,i)=>row(labels[i],[r.matrix,r.peer,r.joint,r.buffer])).join('');
    const [a,b,c]=group.summary[0];
    el('sweep').textContent='Earliest due versus ordered across '+(a+b+c)+' phase combinations · '+a+' faster, '+b+' tied, '+c+' slower.';
    jump(focus);
  }
  el('prev').onclick=()=>jump([...events].reverse().find(n=>n<+clock.value)??0);
  el('next').onclick=()=>jump(events.find(n=>n>+clock.value)??+clock.max);
  el('focusEdge').onclick=()=>jump(focus);
  select.onchange=load;
  clock.oninput=update;
  load();
})();
