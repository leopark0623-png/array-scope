'use strict';
(()=>{
  const el=name=>document.getElementById('sp'+name);
  const ink='#113444',muted='#455f6b',teal='#00695c',rust='#a33f1f';
  const label=(x,y,s,size=15,color=ink,weight=500,anchor='start')=>
    `<text x="${x}" y="${y}" font-size="${size}" fill="${color}" font-weight="${weight}" text-anchor="${anchor}">${s}</text>`;
  const summaries=spareData.groups.map(rows=>{
    const sum=(col,field)=>rows.reduce((a,row)=>a+row[col][field],0);
    const diff=rows.map(r=>r[6][0]-r[4][0]);
    return 'Two copies vs. overlap across this group · '+diff.filter(d=>d<0).length+' faster, '+
      diff.filter(d=>d===0).length+' tied, '+diff.filter(d=>d>0).length+' slower. Total clocks '+
      sum(4,0)+' → '+sum(6,0)+'. External reloads '+sum(4,1)+' → '+sum(6,1)+'.';
  });
  function draw(){
    const group=+el('Group').value, rows=spareData.groups[group], row=+el('Row').value;
    const [i,j,old,newDelay,overlap,drain,two,one]=rows[row-1];
    const [m,k,n,d]=spareData.shapes[j], mask=spareData.masks[i];
    const delta=two[0]-overlap[0], reads=two[1]-overlap[1];
    const verdict=!delta?'Equal time':Math.abs(delta)+' clocks '+(delta<0?'faster':'slower');
    const tone=delta>0?rust:teal;
    const title=`Two copies vs. overlap   ·   ${verdict}`;
    let s=`<svg xmlns="http://www.w3.org/2000/svg" width="880" height="370" viewBox="0 0 880 370" role="img" aria-label="${title}" font-family="DejaVu Sans, sans-serif"><rect width="880" height="370" rx="14" fill="#f1f6f6"/>`;
    s+=label(24,36,title,22,tone,700);
    s+=label(24,68,`Mask ${mask}    /    Shape ${m} × ${k} × ${n}    /    D = ${d}    /    Write delays ${old} → ${newDelay}`,16,muted);
    s+=label(24,107,'SCHEDULE',13,muted,700)+label(236,107,'TOTAL CLOCKS',13,muted,700)+label(848,107,'EXTERNAL READS',13,muted,700,'end');
    const policies=[overlap,drain,one,two], max=Math.max(...policies.map(r=>r[0]));
    policies.forEach(([cycles,count],p)=>{
      const y=144+p*50, color=p===3?tone:p===0?ink:'#587783', w=392*cycles/max;
      s+=label(24,y,['Overlap','Drain','One-copy control','Two copies'][p],17,color,700);
      s+=`<rect x="236" y="${y-18}" width="${w}" height="22" rx="4" fill="${color}"/>`+
         label(248+w,y,cycles,17,color,700)+label(830,y,count,18,color,700,'end');
    });
    s+=label(24,344,`Scratch ${24+Math.max(4,(m+n)*d)} bytes    ·    Three request slots    ·    Same output in all four runs`,15,muted);
    el('Chart').innerHTML=s+'</svg>';
    el('Number').textContent=row+' / '+rows.length;
    el('Why').textContent=`External reloads ${overlap[1]} → ${two[1]}. `+
      (delta>0&&reads<0?'Fewer requests still leave more clocks waiting for replies.':
       reads<0?'An idle slot keeps a pair available until its next use.':
       'A pending write can also feed the next panel before its reply arrives.');
    el('Stats').textContent=summaries[group];
    el('CLI').textContent=`python3 -B examples/spare.py --case ${i} ${j} ${old} ${newDelay}`;
  }
  function select(g,r){
    el('Group').value=String(g);
    el('Row').max=String(spareData.groups[g].length);
    el('Row').value=String(r);
    draw();
  }
  el('Group').onchange=()=>select(+el('Group').value,1);
  el('Row').oninput=draw;
  el('Win').onclick=()=>select(0,spareData.groups[0].findIndex(r=>r[2]===6&&r[3]===4)+1);
  el('Loss').onclick=()=>select(2,spareData.groups[2].findIndex(r=>r[6][0]>r[4][0])+1);
  el('Win').onclick();
})();
