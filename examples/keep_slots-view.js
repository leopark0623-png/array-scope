/* Offline replay of checked C++ events. Each interval uses post-edge state. */
(() => {
  const el = key => document.getElementById('slot'+key);
  const select=el('Case'), time=el('Time'), names=['Head only','Both slots'];
  const notes = {
    gap: 'Word 3 returns at 104. Keeping it through resets at 134 and 148 avoids a retry at 215. Word 2 still leaves first.',
    both: 'The final byte of word 1 is accepted during reset at 79. Only the second reader can offer word 2 at 80.',
    loss: 'At 216 the first reader can retry word 1. The second has three cancelled IDs and waits until 268. Fewer reads can cost more clocks.',
    collision: 'Reset at 104 cancels the incoming reply for word 3. Neither reader can keep a word it has yet to register.'
  };
  let capture, stops, end;

  function plot(t) {
    const c=capture, prior=c.runs[0], saved=c.runs[1], gain=prior.joint-saved.joint;
    const x=v=>100+700*v/end, teal='#00786e', blue='#8ebce6', ink='#183448', rust='#a04524';
    const delta=gain===0?'Same finish':Math.abs(gain)+' clocks '+(gain>0?'earlier':'later');
    let s='<svg xmlns="http://www.w3.org/2000/svg" width="840" height="418" viewBox="0 0 840 418" role="img" aria-label="Four words under two reset policies. '+delta+' with retention.">'+
          '<rect width="840" height="418" fill="#f5f8fa"/><g font-family="DejaVu Sans,sans-serif" fill="'+ink+'">';
    const label=(a,b,str,size=13,anchor='start',color=ink,weight=400)=>{
      s+='<text x="'+a+'" y="'+b+'" text-anchor="'+anchor+'" font-size="'+size+'" font-weight="'+weight+'" fill="'+color+'">'+str+'</text>';
    };
    const box=(a,b,w,h,fill)=>{s+='<rect shape-rendering="crispEdges" x="'+a+'" y="'+b+'" width="'+w+'" height="'+h+'" fill="'+fill+'"/>';};
    const line=(a,b,h,color,dash)=>{s+='<path stroke="'+color+'" stroke-width="1.5" stroke-dasharray="'+dash+'" d="M'+a+' '+b+'v'+h+'"/>';};
    label(24,32,'Trace reply ownership',21,'start',ink,700);
    label(800,32,delta,19,'end',gain<0?rust:teal,700);
    label(24,57,c.bits+' bits  /  ready every '+c.period+' clocks  /  '+c.ids+' IDs  /  '+c.guard+'  /  first '+c.first+'  /  retry '+c.retry);
    for (let i=0;i<2;i++) {
      const r=c.runs[i], y=96+130*i;
      label(24,y-7,names[i],15,'start',ink,700);
      label(800,y-7,r.reads+' reads   ·   matrix '+r.publish+'   ·   finish '+r.joint,14,'end',ink,700);
      for (let word=0;word<4;word++) {
        const top=y+word*22;
        label(82,top+14,'word '+word,12,'end');
        box(100,top,x(r.joint)-100,17,'#e4ebf1');
        for (const [j,e] of r.events.entries()) {
          const stop=r.events[j+1]?.t ?? r.joint;
          if (e.pending.includes(word)) box(x(e.t),top+5,x(stop)-x(e.t),7,blue);
          if (e.stored.includes(word)) box(x(e.t),top,x(stop)-x(e.t),17,teal);
          if (e.sent===word+1 && r.events[j-1]?.sent===word)
            s+='<circle cx="'+x(e.t)+'" cy="'+(top+8.5)+'" r="4" fill="'+ink+'"/>';
        }
      }
      for (const tick of c.resets) line(x(tick),y-1,86,rust,'4 3');
      line(x(t),y-1,86,ink,'none');
    }
    for (let a=0;a<end-20;a+=end>350?100:50) label(x(a),333,a,12,'middle');
    label(800,333,end-1,12,'middle');
    label(24,333,'Clock',12);
    box(24,357,19,7,blue); label(51,365,'In flight');
    box(151,352,19,16,teal); label(178,365,'Stored');
    s+='<circle cx="279" cy="360" r="4" fill="'+ink+'"/>';
    label(292,365,'Delivered');
    line(411,352,16,rust,'4 3'); label(424,365,'Reset');
    line(527,352,16,ink,'none'); label(540,365,'Selected clock '+t);
    label(24,398,'ArrayScope   /   Synthetic C++ capture   /   Two ring words and two response slots',13,'start','#425d70');
    return s+'</g></svg>';
  }

  function draw() {
    const t=Number(time.value);
    el('Chart').innerHTML=plot(t);
    el('Edge').textContent=t+(capture.resets.includes(t)?' · reset':'');
    el('Rows').innerHTML=capture.runs.map((r,i)=>{
      const e=r.events.filter(v=>v.t<=t).pop();
      const issue=e.t===t && e.issue>=0?e.issue:'—';
      const reply=e.t===t && e.reply>=0?e.reply+(e.stale?' stale':''):'—';
      const list=a=>a.join(', ')||'—';
      return '<tr><th scope="row">'+names[i]+'</th>'+
        [issue,reply,list(e.pending),list(e.stored),list(e.cancelled),e.accepted]
          .map(v=>'<td>'+v+'</td>').join('')+'</tr>';
    }).join('');
    el('Back').disabled=t===0;
    el('Next').disabled=t===end-1;
  }
  function load() {
    capture=slotStudy.cases[select.value];
    end=Math.max(...capture.runs.map(r=>r.joint));
    const ticks=capture.runs.flatMap(r=>r.events.map(e=>e.t));
    stops=[...new Set([0,end-1,capture.focus,...ticks])].sort((a,b)=>a-b);
    time.max=end-1;
    time.value=capture.focus;
    el('Note').textContent=notes[select.value];
    draw();
  }
  el('Next').onclick=()=>{time.value=stops.find(v=>v>+time.value) ?? end-1;draw();};
  el('Back').onclick=()=>{time.value=stops.filter(v=>v<+time.value).pop() ?? 0;draw();};
  select.onchange=load;
  time.oninput=draw;
  load();
})();
