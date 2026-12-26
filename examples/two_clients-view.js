(() => {
  const el = id => document.getElementById(id);
  const names = ['Fixed slots', 'Round robin'];
  const notes = {
    reset: [215,'Round robin issues word 1 at 214. Reset at 215 cancels it. The request still takes the grant at 216. The next retry waits until 268. Fixed slots issue at 217, after reset.'],
    earlier: [214,'Reset at 214 suppresses the early issue. Round robin can issue at 215 and keep the reply. Both readers now finish their trace at the same time.'],
    clean: [11,'Both traces finish at 112. With fixed slots the peer is still running after matrix publication. Round robin lets it finish first.'],
    pressure: [134,'One ring word and no staging space make the matrix wait. Round robin delivers the last word at 143. Fixed slots lose an outstanding read to reset at 134 and the retry to reset at 148.']
  };
  const select=el('scenario'), clock=el('clock');
  let runs, stops;

  function plot({runs,results}) {
    const [fast,tie,slow,low,high]=results;
    const ink='#142f44', green='#00685d', rust='#974016', grey='#476072';
    const delta=runs[1].finish-runs[0].finish;
    const end=Math.ceil(Math.max(...runs.map(r=>r.finish))/50)*50;
    const x=n=>172+560*n/end;
    const headline=delta===0?'Same finish':Math.abs(delta)+' clocks '+(delta<0?'earlier':'later');
    let svg='<svg xmlns="http://www.w3.org/2000/svg" width="840" height="410" viewBox="0 0 840 410" role="img" aria-label="Round robin compared with fixed slots. '+headline+'"><rect width="840" height="410" fill="#f5f8fa"/><g font-family="DejaVu Sans,sans-serif">';
    function text(a,b,value,size=14,color=ink,weight=400,align='start') {
      svg+='<text x="'+a+'" y="'+b+'" fill="'+color+'" font-size="'+size+'" font-weight="'+weight+'" text-anchor="'+align+'">'+value+'</text>';
    }
    function box(a,b,w,h,color){
      svg+='<rect x="'+a+'" y="'+b+'" width="'+w+'" height="'+h+'" fill="'+color+'" rx="3"/>';
    }
    text(24,34,'Time to completion',22,ink,700);
    text(808,34,'Round robin  ·  '+headline,17,delta>0?rust:green,700,'end');
    for(let k=0;k<=5;k++){
      const a=x(end*k/5);
      text(a,64,end*k/5,12,grey,400,'middle');
      box(a,73,1,207,'#d2dfe5');
    }
    text(24,64,'Elapsed clocks',13,grey);
    ['Matrix','Trace','Peer'].forEach((label,i)=>{
      const y=78+i*72;
      const key=label.toLowerCase();
      text(24,y+29,label,15,ink,700);
      for(const [j,r] of runs.entries()){
        const v=r[key], top=y+j*25;
        text(157,top+14,j?'RR':'Fixed',12,grey,400,'end');
        box(172,top,x(v)-172,18,j?'#00796c':'#52759b');
        text(x(v)+8,top+14,v,14,ink,700);
      }
    });
    text(24,311,'Round robin across 96 timing pairs',16,ink,700);
    text(808,311,'Difference range  '+low+' to '+(high>0?'+':'')+high+' clocks',13,grey,400,'end');
    let pos=24;
    for(const [n,color] of [[fast,green],[tie,'#a6b9c5'],[slow,'#c16030']]){
      box(pos,326,n*8.25,13,color);
      pos+=n*8.25;
    }
    text(24,363,fast+' earlier',15,green,700);
    text(225,363,tie+' tied',15,grey,700);
    text(425,363,slow+' later',15,rust,700);
    text(24,392,'ArrayScope   /   Synthetic C++ simulation   /   Two clients, one request port and one return port',13,grey);
    return svg+'</g></svg>';
  }

  function draw(){
    const t=Number(clock.value);
    const rows=runs.map(run=>run.events.find(e=>e[0]===t));
    el('edge').textContent=t+(rows.some(r=>r?.[1])?' · reset':'');
    const word=(seq,kind='Trace ')=>(seq>=0?kind+seq:'—');
    el('events').innerHTML=runs.map((run,i)=>{
      const e=rows[i] || [t,0,-1,-1,-1,-1,0,-1];
      const values=[word(e[2]),e[3]>=0?word(e[3]):word(e[4],'Peer '),
        e[5]>=0?word(e[5])+(e[6]?' cancelled':''):word(e[7],'Peer '),word(run.delivered.indexOf(t))];
      return '<tr><th scope="row">'+names[i]+'</th>'+values.map(v=>'<td>'+v+'</td>').join('')+'</tr>';
    }).join('');
    el('back').disabled=t===0;
    el('next').disabled=t===+clock.max;
  }
  function load(){
    const data=twoClients[select.value];
    runs=data.runs;
    clock.max=Math.max(...runs.map(r=>r.finish))-1;
    const [t,story]=notes[select.value];
    stops=[...new Set([0,+clock.max,...runs.flatMap(r=>r.events.map(e=>e[0]))])].sort((a,b)=>a-b);
    clock.value=t;
    el('story').textContent=story;
    el('swap').textContent=select.value==='earlier'?'Move reset to 215':
      select.value==='reset'?'Move reset to 214':'Show reset at 215';
    el('chart').innerHTML=plot(data);
    draw();
  }
  el('back').onclick=()=>{clock.value=stops.filter(x=>x<+clock.value).pop() ?? 0;draw();};
  el('next').onclick=()=>{clock.value=stops.find(x=>x>+clock.value) ?? +clock.max;draw();};
  el('swap').onclick=()=>{select.value=select.value==='reset'?'earlier':'reset';load();};
  select.onchange=load;
  clock.oninput=draw;
  load();
})();
