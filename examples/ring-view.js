'use strict';
(() => {
  const get = id => document.getElementById(id);
  const time = get('ringTime');
  const notes = [
    'One address, three jobs. Reset cancels the first request at clock 1. Its retry succeeds. Does the cancelled request still need the old word?',
    'The first two jobs have identical data. Watch the owner of the reply at clock 2, even though the sink sees the expected bits.',
    'Reset at clock 2 clears the buffered first word. Its replacement read still needs the original address. The sink accepts only one word every five clocks.',
    'Two addresses, eight records from the split-K model. Track the cancelled return at 28, then the live read of a recycled cell at 50.'
  ];
  const colors = ['#b8e6df','#a9cdef','#f6d28b','#c3bce6','#bbdb9e','#ffceb5','#bddee5','#efe1a9'];
  const name = p => p[0].toUpperCase()+p.slice(1);
  function verdict(c) {
    const accepted=c.trace.filter(r=>r[6]>=0 && r[8]>r[6]);
    if(accepted.some((r,i)=>r[7]!==c.words[i]))return 'Wrong data';
    if(c.trace.some(r=>r[16]))return 'Wrong owner';
    return 'Intact';
  }
  function draw() {
    const index=get('ringCase').selectedIndex;
    const cases=ringData.slice(index*3,index*3+3);
    const count=Math.max(...cases.map(c=>c.trace.length));
    const t=Number(time.value), cap=cases[0].capacity;
    const start=Math.min(Math.max(0,t-12),Math.max(0,count-25));
    const stop=Math.min(count,start+25);
    const x=k=>132+(k-start)*29, y=i=>103+i*(cap*34+60);
    const height=y(3)-13;
    let svg='<svg xmlns="http://www.w3.org/2000/svg" role="img" viewBox="0 0 880 '+height+'">'+
      '<title>ArrayScope ring storage at clock '+t+'</title><rect width="100%" height="100%" fill="#0c3040"/>';
    function label(px,py,s,sz=13,color='#ffffff',anchor='start'){
      svg+='<text x="'+px+'" y="'+py+'" fill="'+color+'" font-size="'+sz+'" text-anchor="'+anchor+'" font-family="sans-serif">'+s+'</text>';
    }
    label(18,29,'ARRAYSCOPE   /   Ring contents after each write',17);
    label(855,29,'Model clock '+t,15,'#a4e7e1','end');
    label(18,59,'Clock',13,'#b7d4dc');
    for(let k=start;k<stop;k++)label(x(k)+13,59,k,13,'#b7d4dc','middle');
    const events=[];
    let rows='';
    cases.forEach((c,i)=>{
      const policy=name(c.policy),r=c.trace[t];
      const marker=c.trace.findIndex(a=>a[7]>=2**31 && a[8]>a[6])+1;
      const status=verdict(c);
      label(18,y(i)-10,policy,16);
      label(140,y(i)-10,'First marker '+marker+'   /   Drained '+c.trace.length,14,'#cfe2ec');
      label(855,y(i)-10,status,14,status==='Intact'?'#a4e7e1':'#ffb695','end');
      for(let a=0;a<cap;a++){
        const py=y(i)+a*34;
        label(18,py+19,'Address '+a);
        for(let k=start;k<stop;k++){
          const row=c.trace[k];
          if(!row)continue;
          const owner=row[13]-1-((row[13]-1-a+cap)%cap);
          const color=owner<0?'#204757':colors[owner%colors.length];
          svg+='<rect x="'+x(k)+'" y="'+py+'" width="27" height="27" rx="4" fill="'+color+'"/>';
          if(owner>=0)label(x(k)+13,py+18,owner+1,13,'#0c3040','middle');
        }
      }
      let event='No reply';
      if(!r)event='Drained';
      else if(r[3]>=0){
        const kind=r[5]?'Discard':r[16]?'Alias':'Accept';
        event=kind+' · job '+(r[3]+1)+' read job '+(r[14]+1);
        if(r[16])event+=r[15]===c.words[r[3]]?' · identical bits':' · different bits';
        events.push(policy+' — '+event+'.');
      }
      label(18,y(i)+cap*34+11,event,14,r && r[16]?'#ffb695':'#cfe2ec');
      const writer=!r?'—':r[12]>=0?'Wrote '+(r[12]+1):['Idle','Full','Pinned'][r[17]];
      rows+='<tr>'+[policy,writer,r?r[8]:c.words.length,marker,c.trace.length,status]
        .map(v=>'<td>'+v+'</td>').join('')+'</tr>';
    });
    for(let i=0;i<3;i++){
      svg+='<rect x="'+(x(t)-1)+'" y="'+(y(i)-3)+'" width="29" height="'+(cap*34-1)+'" rx="5" stroke="white" stroke-width="2" fill="none"/>';
    }
    get('ringChart').innerHTML=svg+'</svg>';
    get('ringClock').textContent=t;
    get('ringEvent').textContent=events.join(' ')||'No memory reply at this clock.';
    get('ringRows').innerHTML=rows;
  }
  function jump(){
    const i=get('ringCase').selectedIndex;
    time.max=Math.max(...ringData.slice(i*3,i*3+3).map(c=>c.trace.length))-1;
    time.value=[20,2,4,28][i];
    get('ringNote').textContent=notes[i];
    draw();
  }
  get('ringCase').onchange=get('ringJump').onclick=jump;
  time.oninput=draw;
  jump();
})();
