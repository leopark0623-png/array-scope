(() => {
  'use strict';
  const get = id => document.getElementById(id);
  const mask = get('turnMask'), delay = get('turnDelay');
  mask.innerHTML = Object.keys(turnGrid).sort().map(m=>`<option>${m}</option>`).join('');
  mask.value = '00011';
  const ink = '#13313c', muted = '#47616c', teal = '#006e63', rust = '#a33b19';
  function label(x,y,text,size=15,color=ink,anchor='start',weight=400) {
    return `<text x="${x}" y="${y}" fill="${color}" font-size="${size}" text-anchor="${anchor}" font-weight="${weight}">${text}</text>`;
  }
  function rect(x,y,w,h,fill) {
    return `<rect x="${x}" y="${y}" width="${w}" height="${h}" fill="${fill}" rx="3"/>`;
  }
  function draw() {
    const rows=turnGrid[mask.value], d=Number(delay.value), [first,a,b]=rows[d-1];
    const gap=b[0]-a[0];
    const winner=gap===0?'Equal runtime':(gap>0?'rr':'rr-all')+' saves '+Math.abs(gap)+(Math.abs(gap)===1?' clock':' clocks');
    const detail=first<0?'Identical offers':'First different offer at clock '+first;
    const delta=rows.map(([,x,y])=>y[0]-x[0]);
    const scale=74/Math.max(1,...delta.map(Math.abs));
    let svg='<svg xmlns="http://www.w3.org/2000/svg" width="900" height="460" viewBox="0 0 900 460" font-family="Arial, sans-serif" role="img">';
    svg+='<title>Simulated arbitration with ready mask '+mask.value+' at delay '+d+'. '+winner+'. '+detail+'.</title>';
    svg+=rect(0,0,900,460,'#f1f5f4')+label(26,31,'ARRAYSCOPE    /    ROUND ROBIN',14,teal,'start',700);
    svg+=label(872,31,'C++ model    /    140 bytes    /    Ready '+mask.value,15,muted,'end');
    svg+=label(26,70,'Delay '+d+'   ·   '+winner,25,ink,'start',700)+label(872,69,detail,16,muted,'end');
    svg+=label(26,103,'Clock difference (rr-all minus rr)',15,muted);
    svg+=label(872,103,'Above zero favors rr     /     Below zero favors rr-all',15,muted,'end');
    svg+=rect(32+(d-1)*53,111,46,207,'#dbe6e7')+rect(25,209,850,1,'#8fa4ab');
    delta.forEach((v,k)=>{
      const x=55+53*k, h=Math.abs(v)*scale, color=v>0?teal:rust;
      if (v) {
        svg+=rect(x-14,209-Math.max(0,v)*scale,28,h,color);
        svg+=label(x,v>0?202-h:226+h,(v>0?'+':'')+v,14,color,'middle',700);
      } else svg+=label(x,201,'0',13,muted,'middle');
      svg+=label(x,313,k+1,15,ink,'middle',k+1===d?700:400);
    });
    svg+=label(450,336,'Spill response delay (clocks)',14,muted,'middle');
    const xs=[28,220,347,503,655,808];
    function row(y,values,heading) {
      values.forEach((v,k)=>{svg+=label(xs[k],y,v,heading?14:17,heading?muted:ink,k?'middle':'start',heading?400:700);});
    }
    svg+=rect(16,351,868,96,'white');
    row(373,['Priority update','Clocks','Reload bytes','Max panel wait','Max spill wait','Merge sources'],true);
    [a,b].forEach(([time,p,s,path],k)=>{
      row(402+31*k,[k?'Every transfer':'Contests only',time,8*(path.split('R').length-1),p,s,path],false);
    });
    get('turnPlot').innerHTML=svg+'</svg>';
    get('turnDetail').textContent='Delay '+d+' · '+winner+'. '+detail+'. rr takes '+a[0]+' clocks and rr-all takes '+b[0]+'.';
  }
  mask.onchange=delay.oninput=draw;
  for (const n of [6,8,9]) get('turn'+n).onclick=()=>{mask.value='00011'; delay.value=n; draw();};
  draw();
})();
