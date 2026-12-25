'use strict';
(() => {
  const el=id=>document.getElementById(id);
  const labels=['Unreserved','Reserved','Serial'];
  const notes=[
    'The unreserved reader launches job 3 at clock 19. Two records fit, but three are now committed. Job 2 finds no space at clock 22.',
    'The same 16 grants in 28 clocks move to a different phase. All policies now deliver the marker in 70 clocks.',
    'At clock 60 reset cancels unconsumed work. The reserved reader delivers its marker at clock 65. A cancelled reply still owns a tag until clock 79.',
    'Even an always-ready sink can lose data. Job 2 fills the only slot while the sink waits for job 1.'
  ];
  const runs=()=>readerData.slice(3*Number(el('scenario').value),3*Number(el('scenario').value)+3);
  function draw(){
    const group=runs(),t=Number(el('cursor').value);
    el('number').textContent=String(t);
    const first=Math.max(0,Math.min(t-7,Number(el('cursor').max)-13));
    const svg=['<svg xmlns="http://www.w3.org/2000/svg" width="900" height="434" viewBox="0 0 900 434" role="img"><title>Trace reader events at clock '+t+'</title>'];
    const rect=(x,y,w,h,c)=>svg.push('<rect x="'+x+'" y="'+y+'" width="'+w+'" height="'+h+'" rx="3" fill="'+c+'"/>');
    const text=(x,y,s,c='#f3fafa',size=15,anchor='middle')=>svg.push('<text x="'+x+'" y="'+y+'" font-size="'+size+'" font-family="Arial,sans-serif" font-weight="600" fill="'+c+'" text-anchor="'+anchor+'">'+s+'</text>');
    rect(0,0,900,434,'#102f39');
    const x=j=>242+j*47;
    text(18,29,'Clock',undefined,16,'start');
    text(18,55,'Sink',undefined,16,'start');
    for(let j=0;j<14;j++){
      const u=first+j;
      if(u>Number(el('cursor').max))break;
      const {ready}=group[0];
      text(x(j),29,u,u===t?'#ffe38b':'#c6dce0');
      const open=ready[u%ready.length]==='1';
      text(x(j),55,open?'Yes':'No',open?'#93e6d5':'#ffbbad',13);
    }
    const summary=[],body=[];
    group.forEach(({depth,trace},i)=>{
      const y=78+111*i;
      text(18,y+39,labels[i],undefined,16,'start');
      text(18,y+60,depth+(depth===1?' slot':' slots'),'#b6cdd6',14,'start');
      ['Issue','Reply','Output'].forEach((name,k)=>text(207,y+19+k*30,name,'#cbe0ea',14,'end'));
      for(let j=0;j<14;j++){
        const u=first+j,r=trace[u];
        if(!r){if(u<=Number(el('cursor').max))text(x(j),y+48,'–','#92a9b1');continue;}
        const [reset,issue,,reply,,stale,offer,,sent,,,fail]=r;
        [issue,reply,offer].forEach((id,k)=>{
          const color=k===0?'#98c9ff':k===1?(fail?'#ff8676':stale?'#c3cbd3':'#bcbaff'):sent>offer?'#83e4cd':'#ffc761';
          rect(x(j)-21,y+k*30,42,26,id<0?'#234651':color);
          if(id>=0)text(x(j),y+k*30+19,id+1,'#102f39');
          else if(reset&&k===0)text(x(j),y+18,'RST','#ffae94',12);
        });
      }
      const marker=trace.findIndex(r=>r[7]>=2147483648 && r[8]>r[6])+1;
      const r=trace[t];
      const stats=r?[r[9],r[10],r[8]]:['–','–','–'];
      body.push('<tr>'+[labels[i],...stats,marker||'Lost',trace.length].map(v=>'<td>'+v+'</td>').join('')+'</tr>');
      if(r){
        if(r[11])summary.push(labels[i]+' overflows on job '+(r[3]+1)+'.');
        if(r[5])summary.push(labels[i]+' discards the old reply for job '+(r[3]+1)+'.');
        if(r[10]>depth && !r[11])summary.push(labels[i]+' has promised more slots than it owns.');
      }
    });
    svg.push('<rect x="'+(x(t-first)-23)+'" y="8" width="46" height="389" fill="none" stroke="#ffe38b" stroke-width="2"/>');
    text(18,420,'Output: green = sent, amber = held     /     Reply: red = overflow, grey = cancelled','#cbe0ea',14,'start');
    el('chart').innerHTML=svg.join('')+'</svg>';
    el('rows').innerHTML=body.join('');
    el('summary').textContent=summary.join(' ')||'Clock '+t+' · no overflow or discarded response on this edge.';
  }
  function jump(){
    const i=Number(el('scenario').value);
    el('note').textContent=notes[i];
    el('cursor').max=String(Math.max(...runs().map(r=>r.trace.length))-1);
    el('cursor').value=String([22,22,79,3][i]);
    draw();
  }
  el('cursor').oninput=draw;
  el('jump').onclick=el('scenario').onchange=jump;
  el('scenario').value='0';
  jump();
})();
