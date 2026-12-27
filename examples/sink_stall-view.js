'use strict';
(() => {
  const el = name=>document.getElementById('ss'+name);
  const old = sinkStall.cases[0], safe = sinkStall.cases[1];
  const ink='#ecf7fa', dim='#bfd3dc', orange='#ffb178', green='#60e1c7';
  const label=(x,y,s,color=ink,size=15,anchor='start')=>
    '<text x="'+x+'" y="'+y+'" fill="'+color+'" font-size="'+size+'" text-anchor="'+anchor+'">'+s+'</text>';
  function render(){
    const n=Number(el('Read').value);
    const runs=[old[0],old[n],safe[n]];
    const titles=['Always ready','Original table','Protected table'];
    const x=t=>188+14*(t-20);
    const desc=runs.map((r,i)=>titles[i]+' finishes in '+r.joint+' clocks').join('. ');
    let svg='<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 880 402" role="img" aria-labelledby="ssTitle">'+
      '<title id="ssTitle">'+desc+'</title><rect width="880" height="402" rx="12" fill="#102f42"/><g font-family="sans-serif">'+
      label(22,34,'One missed handshake',ink,21)+label(856,33,'Arrival 21   /   Hold reply '+n,dim,16,'end')+
      label(22,75,'Admission',dim)+label(856,75,'Joint clocks',dim,15,'end');
    for(let t=20;t<=60;t+=5){
      svg+='<path d="M'+x(t)+' 86v248" stroke="#355365"/>'+label(x(t),75,t,dim,14,'middle');
    }
    runs.forEach((r,i)=>{
      const y=116+86*i;
      svg+=label(22,y+4,titles[i])+label(22,y+25,'Start '+r.start,dim,14)+
        label(856,y+16,r.joint,r.joint>147?orange:green,25,'end');
      r.grants.forEach((t,k)=>{
        const a=r.accepted[k],b=r.returns[k],yy=y+22*(k%2);
        svg+='<path d="M'+x(t)+' '+yy+'H'+x(b)+'" stroke="#6594b0" stroke-width="3"/>'+
          '<rect x="'+(x(t)-5)+'" y="'+(yy-5)+'" width="10" height="10" fill="#93bcff"/>'+
          label((x(t)+x(b))/2,yy-5,k+1,ink,12,'middle');
        if(a>b) svg+='<rect x="'+(x(b)-6)+'" y="'+(yy-7)+'" width="14" height="14" fill="'+orange+'"/>';
        svg+='<circle cx="'+x(a)+'" cy="'+yy+'" r="5.5" fill="'+green+'"/>';
      });
    });
    el('HoldPlot').innerHTML=svg+label(22,372,'■  Grant','#93bcff')+label(135,372,'■  Held',orange)+
      label(237,372,'●  Accepted',green)+label(856,372,'Two slots per run   /   Joint limit 147',dim,15,'end')+'</g></svg>';
    const r=old[n];
    el('Text').textContent='Reply '+n+' returns at '+r.returns[n-1]+' and is accepted at '+r.accepted[n-1]+
      (r.grants[7]===old[0].grants[7]?'. The last grant stays at '+r.grants[7]:'. The last grant moves from '+old[0].grants[7]+' to '+r.grants[7])+
      '. Joint finish changes by '+(r.joint-old[0].joint)+' clocks. '+desc+'.';
  }
  el('Read').onchange=render;
  el('Reset').onclick=()=>{el('Read').value='6';render();};
  render();
})();
