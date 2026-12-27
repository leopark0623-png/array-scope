'use strict';
(()=>{
  const el=id=>document.getElementById('ss'+id);
  const ink='#123746', teal='#00685e', rust='#ab401b', tie='#9baeb4';
  const keys=Object.keys(spillSourceData);
  const label=(x,y,s,size=15,c=ink,w=500,anchor='start')=>
    `<text x="${x}" y="${y}" font-size="${size}" font-weight="${w}" fill="${c}" text-anchor="${anchor}">${s}</text>`;
  const color=d=>d>0?teal:d<0?rust:tie;
  const x=t=>103+12*(t-4), y=i=>96+i*17;
  let map=label(24,84,'New',14);
  for(let t=4;t<=64;t+=6)map+=label(x(t)+5,84,t,13,ink,500,'middle');
  const paths={[teal]:'',[rust]:'',[tie]:''};
  keys.forEach((n,i)=>{
    map+=label(68,y(i)+12,n,14,ink,600,'end');
    spillSourceData[n].forEach(([a,b],j)=>{
      paths[color(b[0]-a[0])]+=`M${x(j+4)} ${y(i)}h10v14h-10z`;
    });
  });
  for(const [c,path] of Object.entries(paths))map+=`<path fill="${c}" d="${path}"/>`;
  const counts=Object.values(spillSourceData).flat().map(([a,b])=>color(b[0]-a[0]));
  const count=c=>counts.filter(v=>v===c).length;
  function draw(){
    const old=+el('Old').value,n=el('New').value;
    const [a,b]=spillSourceData[n][old-4],d=b[0]-a[0];
    const verdict=d===0?'Tie':(d>0?'Overlap':'Drain')+' wins by '+Math.abs(d)+' clocks';
    let s=`<svg xmlns="http://www.w3.org/2000/svg" width="880" height="370" viewBox="0 0 880 370" role="img" aria-label="Old delay ${old}, new delay ${n}. ${verdict}" font-family="DejaVu Sans, sans-serif"><rect width="880" height="370" rx="14" fill="#f2f6f6"/>`;
    s+=label(24,33,'Old write delay  /  clocks',20,ink,700)+
      label(426,33,'Overlap '+count(teal),16,teal,700)+label(591,33,'Tie '+count(tie),16,ink,600)+
      label(705,33,'Drain '+count(rust),16,rust,700)+map;
    s+=`<rect x="${x(old)-2}" y="${y(keys.indexOf(n))-2}" width="14" height="18" stroke="${ink}" stroke-width="2.5" fill="none"/>`;
    s+=label(24,229,'Old '+old+'   /   New '+n,18,ink,700)+label(834,229,verdict,20,d?color(d):ink,700,'end');
    ['Schedule','Install edge','Reload path','Waits','Total clocks'].forEach((name,i)=>{
      s+=label([24,204,384,590,710][i],266,name,15,ink,600);
    });
    [a,b].forEach(([cycles,waits,install,route],i)=>{
      const yy=300+42*i,c=i?rust:teal;
      s+=`<rect x="14" y="${yy-24}" width="850" height="37" rx="5" fill="#fff"/>`;
      [i?'Drain':'Overlap',install,route,waits,cycles].forEach((val,j)=>{
        s+=label([24,204,384,590,710][j],yy,val,18,j===0||j===4?c:ink,700);
      });
    });
    el('Chart').innerHTML=s+'</svg>';
    el('Time').textContent=String(old);
    el('Why').textContent=verdict+'. '+(d<0?
      'Overlap installs two clocks earlier but misses the retained second pair twice. Drain reuses all four pairs.':
      'External reads cost extra transfers. A pending write can forward data before it retires.')+
      ' Both schedules publish the same four numbers.';
    el('CLI').textContent='python3 -B examples/spill_source.py --case '+old+' '+n;
  }
  function choose(old,n){el('Old').value=String(old);el('New').value=String(n);draw();}
  el('Old').oninput=draw;
  el('New').onchange=draw;
  el('Loss').onclick=()=>choose(6,4);
  el('Gain').onclick=()=>choose(60,12);
  draw();
})();
