'use strict';
(() => {
  const get = id=>document.getElementById('dd'+id);
  const designs=dualLimits.filter(([,q,r])=>q==='101' && r==='1010');
  const colors=['#ffbc83','#6ae1c9'];
  const peak=table=>Math.max(...table.map(row=>row.time));
  function select([depth,q,r,rows],limit) {
    return Array.from({length:55},(_,t)=>{
      const candidates=rows.filter(([s,j])=>s>=t && j[0]<=limit);
      const [s,j,p]=candidates.reduce((a,b)=>a[2][0]<=b[2][0]?a:b);
      return {s,joint:j[0],time:p[0]-t,cmd:
        ['python3 -B examples/dual_deadline.py --replay',depth,q,r,limit,t,'peer'].join(' ')};
    });
  }
  function draw() {
    const limit=+get('Limit').value, t=+get('Time').value;
    const tables=designs.map(d=>select(d,limit));
    get('Edge').textContent=String(t);
    get('Summary').textContent='Worst peer time across all arrivals falls from '+peak(tables[0])+
      ' to '+peak(tables[1])+' clocks. Arrivals over budget with one slot — '+
      tables[0].filter(v=>v.time>65).length+' of 55. Both slots together meet both deadlines for all arrivals.';
    get('Rows').innerHTML=tables.map((table,i)=>{
      const v=table[t];
      return '<tr><th scope="row">'+(i+1)+'</th>'+[v.s,v.joint,v.time,65-v.time]
        .map(n=>'<td>'+n+'</td>').join('')+'</tr>';
    }).join('');
    get('Replay').textContent=tables.map(a=>a[t].cmd).join('\n');
    const x=i=>68+14*i, y=v=>375-6*(v-30);
    const text=(a,b,value,size=15,fill='#ccdfeb',anchor='start')=>
      '<text x="'+a+'" y="'+b+'" font-size="'+size+'" fill="'+fill+'" text-anchor="'+anchor+'">'+value+'</text>';
    let svg='<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 884 468" role="img" aria-labelledby="ddTitle">'+
      '<title id="ddTitle">Worst peer time from arrival. Joint limit '+limit+'. Selected arrival '+t+'.</title>'+
      '<rect width="884" height="468" rx="12" fill="#102f42"/><g font-family="sans-serif">'+
      text(25,37,'Time to complete eight reads',22,'white')+
      text(853,36,'Joint limit '+limit+' clocks',17,'white','end')+
      text(25,74,'Worst peer time in model clocks')+
      text(435,74,'●  One slot  /  max '+peak(tables[0]),16,colors[0])+
      text(651,74,'◆  Two slots  /  max '+peak(tables[1]),16,colors[1]);
    for(const v of [30,40,50,60,65,70]) {
      svg+=text(52,y(v)+5,v,14,'#ccdfeb','end')+
        '<path d="M60 '+y(v)+'h776" stroke="'+(v===65?'white" stroke-dasharray="5 4':'#38596d')+'"/>';
    }
    svg+='<path d="M'+x(t)+' 105v280" stroke="#ffffff" stroke-dasharray="3 4"/>';
    for(const i of [0,5,10,15,20,25,30,35,40,45,50,54]) svg+=text(x(i),408,i,14,'white','middle');
    tables.forEach((table,k)=>table.forEach(({time},i)=>{
      const a=x(i), b=y(time);
      if(i===t) svg+='<circle cx="'+a+'" cy="'+b+'" r="8" fill="none" stroke="white"/>';
      svg+=k===0?'<circle cx="'+a+'" cy="'+b+'" r="4" fill="'+colors[k]+'"/>':
        '<path d="M'+a+' '+(b-5)+'l5 5 -5 5 -5 -5z" fill="'+colors[k]+'"/>';
    }));
    get('Chart').innerHTML=svg+text(443,445,'Burst arrival edge',16,'white','middle')+
      text(853,445,'Dashed line at 65',14,'#ccdfeb','end')+'</g></svg>';
  }
  get('Limit').onchange=get('Time').oninput=draw;
  get('Worst').onclick=()=>{
    const table=select(designs[1],+get('Limit').value);
    get('Time').value=String(table.findIndex(v=>v.time===peak(table)));
    draw();
  };
  draw();
})();
