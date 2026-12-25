'use strict';
(() => {
  const {lines,squares,ordered,probes,stats,clocks}=payloadData;
  const suites=[squares,ordered,probes], names=['Square matrices','Sorted by field','Distinct signatures'];
  const el=id=>document.getElementById(id);
  const bits=(rows,key)=>rows.map(r=>(r['MKND'.indexOf(key[0])]>>Number(key.slice(1)))&1);
  for(const id of ['left','right'])
    el(id).innerHTML=lines.map(l=>'<option>'+l+'</option>').join('');
  function draw(){
    const a=el('left').value,b=el('right').value,k=el('kind').value;
    const fixed=k==='0'||k==='1', suite=Number(el('suite').value);
    el('right').disabled=fixed;
    const right=fixed?'Set '+k:b;
    const label=fixed?a+' stuck at '+k:k==='swap'?'Swap '+a+' and '+b:'Copy '+b+' into '+a;
    const svg=['<svg xmlns="http://www.w3.org/2000/svg" width="900" height="350" viewBox="0 0 900 350" role="img" aria-labelledby="chartTitle"><title id="chartTitle">Six jobs testing a descriptor fault</title>'];
    const rect=(x,y,w,h,c)=>svg.push(`<rect x="${x}" y="${y}" width="${w}" height="${h}" rx="5" fill="${c}"/>`);
    const text=(x,y,s,c='#ecf4f5',size=16,align='middle')=>svg.push(`<text x="${x}" y="${y}" fill="${c}" font-family="Arial,sans-serif" font-size="${size}" font-weight="600" text-anchor="${align}">${s}</text>`);
    rect(0,0,900,350,'#102f39');
    text(22,35,label,'#fff',21,'start');
    const x=i=>300+63*i;
    for(let i=0;i<6;i++)text(x(i),35,'Job '+(i+1),'#c5d8dd',14);
    text(785,35,'Revealing jobs','#c5d8dd',15);
    const counts=suites.map((rows,j)=>{
      const l=bits(rows,a),r=fixed?Array(6).fill(Number(k)):bits(rows,b);
      const diff=l.map((n,i)=>n!==r[i]),n=diff.filter(Boolean).length;
      const y=61+j*95;
      text(22,y+39,names[j],'#ffffff',17,'start');
      text(785,y+40,n?n+' of 6':'Hidden',n?'#8ce6cd':'#ffcf99',18);
      [l,r].forEach((row,h)=>{
        text(235,y+22+34*h,h?right:a,'#c3d8dd',15);
        row.forEach((v,i)=>{
          rect(x(i)-27,y+34*h,54,30,diff[i]?'#ffb1ac':'#28505c');
          text(x(i),y+21+34*h,v,diff[i]?'#491a23':'white');
        });
      });
      if(suite===j) el('jobs').innerHTML=rows.map((row,i)=>
        '<tr>'+[i+1,...row,diff[i]?'Yes':'No'].map(v=>'<td>'+v+'</td>').join('')+'</tr>').join('');
      return n;
    });
    el('plot').innerHTML=svg.join('')+'</svg>';
    el('result').textContent=!fixed&&a===b?'Choose different bits to create a fault.':
      names.map((s,i)=>s+' '+counts[i]+'/6').join('  ·  ');
    const hits=Object.values(stats).reduce((sum,row)=>sum+row[suite],0);
    el('stats').textContent=hits.toLocaleString('en-US')+' of 1,457 modeled faults detected across six jobs. Full runs took '+clocks[suite].toLocaleString('en-US')+' model clocks.';
  }
  for(const id of ['left','right','kind','suite']) el(id).onchange=draw;
  el('example').onclick=()=>{
    el('left').value='M4'; el('right').value='D7'; el('kind').value='swap'; el('suite').value='2'; draw();
  };
  el('example').onclick();
})();
