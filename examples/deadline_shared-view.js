'use strict';
(() => {
  const {rows,starts} = sharedDeadlineData;
  const get = name => document.getElementById('sd'+name);
  const slider = get('Arrival');
  const direct = rows.map((_,i)=>i);
  const orange='#ffb474', mint='#76e3cd', ink='#d3e4ed';
  const x = i=>74+14*i;
  const text = (a,b,label,color=ink,size=15,anchor='start') =>
    '<text x="'+a+'" y="'+b+'" fill="'+color+'" font-size="'+size+'" text-anchor="'+anchor+'">'+label+'</text>';
  function chart(t) {
    let svg='<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 884 510" role="img" aria-labelledby="sdTitle">'+
      '<title id="sdTitle">Worst joint completion and peer time for arrival edges 0 to 54. Selected edge '+t+'.</title>'+
      '<rect width="884" height="510" rx="12" fill="#102f42"/><g font-family="sans-serif">'+
      text(26,36,'Shared port  /  8 peer reads','white',21)+text(493,35,'●  Immediate',orange,17)+
      text(646,35,'◆  First safe start',mint,17)+
      text(26,76,'Worst joint completion  ·  clocks from launch','white',17)+
      text(853,76,'Deadline 147',ink,15,'end')+
      text(26,288,'Longest peer time  ·  clocks from arrival','white',17);
    const line=(a,b,c,d,color,style='')=>
      '<line x1="'+a+'" x2="'+c+'" y1="'+b+'" y2="'+d+'" stroke="'+color+'" '+style+'/>';
    svg+=line(x(t),91,x(t),439,'white','stroke-dasharray="3 4"');
    function track(field,ticks,scale) {
      const y=n=>scale(n);
      for(const v of ticks) {
        const limit=field==='joint' && v===147;
        svg+=text(58,y(v)+5,v,ink,14,'end')+
          line(67,y(v),841,y(v),limit?'white':'#36566a',limit?'stroke-dasharray="6 4"':'');
      }
      for(const [schedule,color] of [[direct,orange],[starts,mint]]) {
        schedule.forEach((s,i)=>{
          const v=rows[s][field]-(field==='peer'?i:0);
          const a=x(i)+(schedule===direct?-3:3), b=y(v);
          if(i===t) svg+='<circle cx="'+a+'" cy="'+b+'" r="8" fill="none" stroke="white"/>';
          svg+=schedule===direct ?
            '<circle cx="'+a+'" cy="'+b+'" r="3.5" fill="'+color+'"/>' :
            '<path d="M'+a+' '+(b-4)+'l4 4 -4 4 -4 -4z" fill="'+color+'"/>';
        });
      }
    }
    track('joint',[145,146,147,148,149,150],v=>235-26*(v-145));
    track('peer',[58,61,64,67,70],v=>431-9*(v-58));
    for(const i of [0,5,10,15,20,25,30,35,40,45,50,54]) svg+=text(x(i),462,i,ink,14,'middle');
    get('Plot').innerHTML=svg+text(452,492,'Burst arrival edge',ink,16,'middle')+'</g></svg>';
  }
  function draw() {
    const t=Number(slider.value), start=starts[t];
    get('Edge').textContent=String(t);
    get('Result').textContent=(t===start?'Admit immediately.':'Hold for '+(start-t)+' clocks until edge '+start+'.')+
      ' Worst joint finish changes from '+rows[t].joint+' to '+rows[start].joint+
      ' clocks. Worst peer time changes from '+(rows[t].peer-t)+' to '+(rows[start].peer-t)+' clocks.';
    const commands=[];
    get('Rows').innerHTML=[t,start].map((s,i)=>{
      const r=rows[s], name=i?'First safe':'Immediate';
      const cmd='python3 -B examples/shared_deadline.py --replay '+s+' ';
      commands.push('# '+name+' — joint, then peer',cmd+[r.phase,...r.edges].join(' '),
        cmd+[r.peerPhase,...r.peerEdges].join(' '));
      return '<tr><th scope="row">'+name+'</th>'+[s,r.joint,r.late+' / '+r.runs,r.peer-t]
        .map(v=>'<td>'+v+'</td>').join('')+'</tr>';
    }).join('');
    get('Command').textContent=commands.join('\n');
    chart(t);
  }
  function select(score) {
    slider.value=String(direct.reduce((a,b)=>score(a)>=score(b)?a:b));
    draw();
  }
  slider.oninput=draw;
  get('Peak').onclick=()=>select(i=>rows[i].joint);
  get('Wait').onclick=()=>select(i=>starts[i]-i);
  draw();
})();
