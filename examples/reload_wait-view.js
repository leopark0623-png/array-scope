'use strict';
(()=>{
  const el=id=>document.getElementById('rw'+id);
  const cases=reloadWaitCases;
  const names=['One copy','One, no width bias','Evict younger','Evict older'];
  const colors=['#183b55','#ac491e','#006d65'];
  const label=(x,y,s,size=15,fill=colors[0],weight=500,anchor='start')=>
    `<text x="${x}" y="${y}" font-size="${size}" fill="${fill}" font-weight="${weight}" text-anchor="${anchor}">${s}</text>`;
  el('Case').innerHTML=cases.map(([mask,old],i)=>
    `<option value="${i}">${mask} · ${old===null?'variable delays':'old delay '+old}</option>`).join('');
  function table(){
    const [,,,runs,details]=cases[+el('Case').value], k=+el('Policy').value;
    el('Path').textContent=runs[k][4]+' · R external, K retained, Y forwarded';
    el('Table').innerHTML=details?
      '<table><caption>Physical reads · absolute edge numbers</caption><thead><tr>'+
      ['Tag','Issue','Due','First open','Reply'].map(t=>'<th>'+t+'</th>').join('')+
      '</tr></thead><tbody>'+details[k].map(r=>'<tr>'+r.map(x=>'<td>'+x+'</td>').join('')+'</tr>').join('')+'</tbody></table>':
      'Run the command below for this trace. The offline tables cover old delay 4 and the variable-delay example.';
  }
  function draw(){
    const [mask,old,reset,runs]=cases[+el('Case').value];
    const variable=old===null;
    const a=variable?2:0,b=variable?3:2;
    const delta=runs[b][0]-runs[a][0];
    const signed=n=>n>0?'+'+n:String(n);
    const total=r=>r[1]+r[2]+r[3];
    const title=mask+'   /   '+names[b]+' vs '+names[a]+'   ·   '+signed(delta)+' clocks';
    let s=`<svg xmlns="http://www.w3.org/2000/svg" width="880" height="370" viewBox="0 0 880 370" role="img" aria-label="${title}" font-family="DejaVu Sans, sans-serif"><rect width="880" height="370" rx="14" fill="#f1f6f6"/>`+label(24,36,title,21,colors[0],700);
    ['Base','Alignment','Contention'].forEach((part,i)=>{
      const x=24+i*145;
      s+=`<rect x="${x}" y="58" width="15" height="15" rx="3" fill="${colors[i]}"/>`+label(x+22,71,part);
    });
    ['POLICY','READ WAIT CLOCKS','READS','TOTAL'].forEach((t,i)=>{
      s+=label([24,217,732,846][i],112,t,14,colors[0],700,i>=2?'end':'start');
    });
    const scale=400/Math.max(...runs.map(total));
    runs.forEach((r,i)=>{
      const y=150+51*i;
      s+=label(24,y,names[i],16,colors[0],i===b?700:500);
      let x=217;
      r.slice(1,4).forEach((n,j)=>{
        const w=n*scale;
        s+=`<rect x="${x}" y="${y-20}" width="${w}" height="27" fill="${colors[j]}"/>`;
        if(w>=16)s+=label(x+w/2,y-1,n,13,'#fff',700,'middle');
        x+=w;
      });
      s+=label(x+9,y,total(r),16)+label(732,y,r[4].split('R').length-1,16,colors[0],500,'end')+
         label(846,y,r[0],18,colors[0],700,'end');
    });
    const diff=[1,2,3].map(i=>runs[b][i]-runs[a][i]);
    const rest=delta-total(runs[b])+total(runs[a]);
    const summary=['Base','Alignment','Contention','Other clocks'].map((v,i)=>v+' '+signed([...diff,rest][i])).join('   ·   ');
    el('Chart').innerHTML=s+label(24,345,summary,17,colors[0],700)+'</svg>';
    el('Summary').textContent=title+'. '+summary+'.';
    el('Setup').textContent=(variable?'Directed case · 2 × 6 × 4 · logical delays 6, 5, 5, 18, 18, 7':
      '3 × 4 × 3 · write delays '+old+' then 4 · read delay 3')+' · reset edge '+reset+' · 30 bytes of scratch.';
    el('Command').textContent='python3 -B examples/reload_wait.py '+(variable?'--reverse':'--case '+mask+' '+old);
    table();
  }
  function select(mask,old){
    el('Case').value=String(cases.findIndex(c=>c[0]===mask&&c[1]===old));
    draw();
  }
  el('Case').onchange=draw;
  el('Policy').onchange=table;
  el('Uneven').onclick=()=>select('101000',4);
  el('Even').onclick=()=>select('100100',4);
  el('Reverse').onclick=()=>select('000101',null);
  el('Uneven').onclick();
})();
