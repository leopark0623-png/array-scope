'use strict';
(() => {
  const el=id=>document.getElementById('ob'+id);
  const teal='#72e6ce',blue='#9fc9ff',amber='#ffba81',muted='#bfd5df',white='#f3f9fa';
  const text=(x,y,t,c=white,size=16,anchor='start')=>
    '<text x="'+x+'" y="'+y+'" text-anchor="'+anchor+'" font-size="'+size+'" fill="'+c+'">'+t+'</text>';
  const box=(x,y,w,h,c)=>'<rect x="'+x+'" y="'+y+'" width="'+w+'" height="'+h+'" rx="6" fill="'+c+'"/>';
  const labels=['Two slots','Two slots + one word'];
  const limits=[145,146,147,148,149,150];
  // Minimize separately for each arrival, then take the worst arrival.
  const bounds=outputStudy.tables.map(rows=>limits.map(limit=>{
    const values=Array.from({length:55},(_,t)=>Math.min(...rows
      .filter(([s,j])=>s>=t && j[0]<=limit).map(([s,j,p])=>p[0]-t)));
    return Math.max(...values);
  }));
  function render(){
    const d=Number(el('Hold').value);
    const runs=outputStudy.cases.map(group=>group[d]);
    const report=runs.map((r,i)=>labels[i]+': read 3 granted at '+r.grants[2]+', joint finish '+r.joint).join('. ')+'.';
    el('Text').textContent=report;
    let svg='<svg xmlns="http://www.w3.org/2000/svg" role="img" aria-labelledby="obTitle" viewBox="0 0 888 404">'+
      '<title id="obTitle">Worst peer time across 55 arrivals and one replay. '+report+'</title>'+
      box(0,0,888,404,'#102f42')+'<g font-family="sans-serif">'+
      text(22,34,'Worst peer turnaround',white,22)+text(864,33,'65-clock limit  /  Up to 3 stalled clocks',muted,15,'end')+
      text(22,73,'Joint limit',muted);
    limits.forEach((limit,k)=>{
      const x=237+106*k;
      svg+=text(x+47,73,limit,muted,16,'middle');
      bounds.forEach((row,i)=>{
        const ok=row[k]<=65,y=86+i*48;
        svg+=box(x,y,94,40,ok?'#165150':'#543f38')+
          text(x+47,y+26,ok?row[k]:'Miss',ok?teal:amber,17,'middle');
      });
    });
    svg+='<path d="M22 196H866" stroke="#436273"/>'+
      text(22,231,'Replay at start 24',white,21)+text(864,231,'Reply 1 held for '+d+' clocks',muted,15,'end');
    ['Reply 1 in','Accepted','Grant 3','Joint finish'].forEach((name,k)=>{
      svg+=text(310+k*157,270,name,muted,15,'middle');
    });
    runs.forEach((r,i)=>{
      svg+=text(22,112+i*48,labels[i])+text(22,309+i*53,labels[i]);
      [r.returns[0],r.accepted[0],r.grants[2],r.joint].forEach((v,k)=>{
        const x=310+k*157,y=283+i*53;
        svg+=box(x-68,y,136,40,'#203f53')+
          text(x,y+27,v,k===3?(v>147?amber:teal):blue,18,'middle');
      });
    });
    el('Plot').innerHTML=svg+'</g></svg>';
  }
  el('Hold').onchange=render;
  render();
})();
