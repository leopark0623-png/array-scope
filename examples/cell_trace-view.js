'use strict';
(() => {
  const get=id=>document.getElementById('cell'+id);
  const clock=get('Time');
  const green='#006c60', red='#b13719', blue='#264e72', gray='#536b7e';
  const cell=i=>'C['+Math.floor(i/2)+','+i%2+']';
  const actions={T:'Panel MAC', M:'Merge', C:'Stage', V:'Publish'};
  const hex=x=>x.toString(16).toUpperCase().padStart(2,'0');
  function draw(){
    const ring=get('Ring').value, pace=get('Pace').value, data=cellTrace[ring+pace], mode=get('Mode').value;
    const atEnd=clock.value===clock.max;
    clock.max=String(data.clocks-1);
    if(atEnd || Number(clock.value)>=data.clocks)clock.value=clock.max;
    const i=Number(get('Index').value), stop=Number(clock.value);
    const paths=data.paths[Number(mode==='lane'||mode==='both')], path=paths[i];
    const observed=path.filter(row=>row[0]<=stop);
    const fault=data.outcomes[mode], loss=fault.descriptor.first;
    const bad=loss!==null && stop>=loss, seen=fault.first!==null && stop>=fault.first;
    const published=stop>=data.publish, finished=stop>=data.record.at(-1)[0];
    const matrix=published?fault.matrix:'pending';
    const record=bad?'mismatch':finished?'complete':'pending';
    const error=observed.find(e=>e[5]!==e[6]);
    const label=(x,y,s,size=15,color='#16364b',anchor='start',weight=550)=>
      `<text x="${x}" y="${y}" fill="${color}" font-size="${size}" font-weight="${weight}" text-anchor="${anchor}">${s}</text>`;
    const box=(x,y,w,h,fill)=>`<rect x="${x}" y="${y}" width="${w}" height="${h}" rx="6" fill="${fill}"/>`;
    let s=`<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 880 370" width="880" height="370" font-family="DejaVu Sans,sans-serif" role="img"><title>Output and record through clock ${stop}</title>`;
    s+=box(0,0,880,370,'#eff5f7')+label(24,32,'ARRAYSCOPE   /   SIGNED OUTPUT REPLAY',14,green,'start',700);
    s+=label(854,32,(pace?'Paced':'Full rate')+'   ·   '+ring+' ring words    ·    '+data.holds+' total holds    ·    Clock '+stop,14,gray,'end');
    s+=label(24,72,cell(i)+'   /   '+(published?'Published '+path.at(-1)[6]+'    ·    Expected '+path.at(-1)[5]:'Awaiting publication'),23,blue,'start',700);
    paths.forEach((p,j)=>{
      const x=24+117*(j%2),y=92+54*Math.floor(j/2);
      const v=p.at(-1), wrong=published && v[5]!==v[6];
      s+=box(x,y,108,46,wrong?'#faddd4':j===i?'#b6e7e1':'#fff');
      if(j===i)s+=`<rect x="${x}" y="${y}" width="108" height="46" rx="6" fill="none" stroke="#006c60" stroke-width="2"/>`;
      s+=label(x+54,y+30,published?v[6]:'—',21,wrong?red:blue,'middle',700);
    });
    const state=(y,name,value,detail)=>{
      const c=['wrong','mismatch'].includes(value)?red:value==='pending'?gray:green;
      s+=label(284,y,name,17,blue)+label(475,y,value.toUpperCase(),16,c,'start',750)+label(284,y+25,detail,15,gray);
    };
    state(121,'Matrix',matrix,seen?'First PE difference at '+fault.first+' in C[1,1]':'No PE difference observed so far');
    state(201,'Descriptor',record,bad?'Missing offer at '+loss:finished?'All recorded bytes match the prediction':'Recording still open');
    const start=50, end=data.clocks-1, x=t=>178+(t-start)*650/(end-start);
    const marks=(y,name,events)=>{
      s+=label(24,y+5,name,14,gray);
      s+=`<path d="M178 ${y} H828" stroke="#b1c7d0" stroke-width="2"/>`;
      for(const [t,c] of events)if(t<=stop)s+=`<circle cx="${x(t)}" cy="${y}" r="4.4" fill="${c}"/>`;
    };
    marks(272,cell(i)+' events',path.map(e=>[e[0],e[5]!==e[6]?red:green]));
    marks(304,'Final record',data.record.map(e=>[e[0],bad?red:green]));
    if(stop>=start)s+=`<path d="M${x(stop)} 255 v61" stroke="#102e46" stroke-width="1.5"/>`;
    for(const t of Array.from({length:8},(_,i)=>Math.round(start+i*(end-start)/7)))s+=label(x(t),335,t,13,gray,'middle');
    s+=label(24,355,'Wall clock    /    Matching events in teal, differences in rust. The timeline starts at 50.',13,gray);
    get('Chart').innerHTML=s+'</svg>';
    get('Clock').textContent=String(stop);
    get('Reason').textContent=error?
      'At '+error[0]+', the injected lane reads −6 as 250. The product changes by 256 × 3 = 768. A new panel clears the local sum, but the merged error remains.':
      seen?'The fault is in C[1,1]. This output still agrees with the reference.':
      'Each panel MAC adds one signed product. Merge combines the panel with earlier panels. Stage holds a result until publication.';
    get('Rows').innerHTML=observed.map(([t,op,q,a,b,want,got])=>
      '<tr'+(want!==got?' style="color:#a53318;background:#fff0ea"':'')+'><td>'+t+'</td><td>'+actions[op]+
      '</td><td>'+(op==='T'?'k='+q+' · '+a+' × '+b:op==='M'?'Panel at '+q:'—')+'</td><td>'+want+
      '</td><td>'+got+'</td><td>'+(got-want)+'</td></tr>').join('')||'<tr><td colspan="6">No updates yet</td></tr>';
    const offers=data.record.filter(r=>r[0]<=stop);
    get('Record').textContent=(data.install<=stop?'Final descriptor appended at '+data.install+'. ':'')+
      (offers.length?'Predicted offers · '+offers.map(([t,,v,,fire])=>t+' '+hex(v)+(fire?' accepted':' held')).join(' / ')+
       (bad?'. Recorder shows idle.':'. Recorder agrees.'):'No final descriptor offer expected yet.');
    get('CLI').textContent='python3 -B examples/cell_trace.py --ring '+ring+(pace?' --paced':'')+' --cell '+i+' --fault '+mode+' --through '+stop;
    const jump=t=>{clock.value=String(t);draw();};
    get('First').disabled=fault.first===null && loss===null;
    get('First').onclick=()=>jump(Math.min(fault.first??Infinity,loss??Infinity,data.clocks-1));
    get('Publish').onclick=()=>jump(data.publish);
    get('End').onclick=()=>jump(data.clocks-1);
  }
  for(const key of ['Mode','Ring','Pace','Index'])get(key).onchange=draw;
  clock.oninput=draw;
  draw();
})();
