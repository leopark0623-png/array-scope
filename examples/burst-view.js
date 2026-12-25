'use strict';
(() => {
  const get = id => document.getElementById(id);
  const select = get('burstChoice'), slider = get('burstTime');
  const failed = r => r.worst > 3;
  const featured = resetGraph.findIndex(r=>r.resets.length===8 && failed(r));
  const ink='#122e49', muted='#49647a', green='#006d63', blue='#20588c', rust='#a6381c';
  const box = (x,y,w,h,c,r=3) =>
    `<rect x="${x}" y="${y}" width="${w}" height="${h}" rx="${r}" fill="${c}"/>`;
  const text = (x,y,t,size=15,c=ink,weight=500,anchor='start') =>
    `<text x="${x}" y="${y}" fill="${c}" font-weight="${weight}" font-size="${size}" text-anchor="${anchor}">${t}</text>`;
  function draw(jump) {
    const row = resetGraph[+select.value];
    const {delays,mask,h,resets,paths,spans} = row;
    const last = resets.at(-1), end = last+Math.max(...spans);
    slider.max=end;
    if(jump) slider.value=last+1;
    const t=+slider.value, dx=818/(end+1), x=i=>119+dx*i;
    const details=[];
    let svg='<svg xmlns="http://www.w3.org/2000/svg" width="960" height="452" viewBox="0 0 960 452" role="img" aria-label="Occupied read tags across repeated resets" font-family="DejaVu Sans,sans-serif">';
    svg+=box(0,0,960,452,'white')+text(16,34,'Which tags survive reset?',24,ink,700)
      +text(940,32,'ARRAYSCOPE   /   SYNTHETIC CLOCKS',13,muted,700,'end')
      +text(16,63,`Delays ${delays.join(' / ')}    •    Mask ${mask}    •    ${resets.length} reset${resets.length===1?'':'s'}    •    Recovery measured from clock ${last}`,16)
      +text(16,104,'Clock',14,muted,700)+box(x(t),78,dx-1,271,'#ffe19a');
    for(let i=0;i<=end;i++){
      if(resets.includes(i)) svg+=box(x(i),110,dx-1,239,'#f3dcec');
      if(i%2===0 || dx>26) svg+=text(x(i)+dx/2,104,i,13,ink,600,'middle');
      if(resets.includes(i)) svg+=text(x(i)+dx/2,127,'X',13,'#782259',700,'middle');
    }
    paths.forEach((path,side)=>{
      const y=165+side*118, name=side?'Timeout '+h:'Eager', stop=last+spans[side];
      const color=side?blue:green;
      svg+=text(16,y-17,name,16,color,700)
        +text(119,y-17,`Publish at ${stop}   /   ${spans[side]} recovery clocks`,15,ink,600);
      const busy=[];
      for(const tag of [0,1]){
        const top=y+tag*32;
        svg+=text(16,top+18,'Tag '+tag,14,muted);
        let word='';
        for(let i=0;i<=stop;i++){
          const event=path.find(e=>e[0]===i && e[2]===tag);
          if(i===t && word) busy.push(tag+' ('+word+')');
          if(event && event[1]===event[1].toUpperCase()) word=event[1];
          if(word){
            const fill=event?(event[1]==='s'?rust:color):(side?'#b7d4ed':'#a9dcd3');
            svg+=box(x(i),top,dx-1,24,fill,2);
            if(event) svg+=text(x(i)+dx/2,top+17,event[1],14,'white',700,'middle');
          } else if(i===stop && tag===0){
            svg+=box(x(i),top,dx-1,24,ink)+text(x(i)+dx/2,top+17,'V',14,'white',700,'middle');
          } else if(!resets.includes(i)) svg+=box(x(i)+2,top+11,dx-5,2,'#d1dce4');
          if(event && event[1]===event[1].toLowerCase()) word='';
        }
      }
      const action=path.find(e=>e[0]===t);
      const message=t>stop?'finished':t===stop?'publish':resets.includes(t)?'reset':
        action?({A:'send A',B:'send B',a:'accept A',b:'accept B',s:'discard stale reply'}[action[1]]+' on tag '+action[2]):
        t>=stop-6?'execute':mask[t%5]==='0'?'closed':'idle';
      details.push(name+' — '+(t>stop?'':('busy before edge: '+(busy.join(', ')||'none')+'. '))+message);
    });
    svg+=text(16,380,'A / B   Send',14,ink,700)+text(171,380,'a / b   Accept',14,ink,700)
      +text(348,380,'s   Discard',14,rust,700)+text(494,380,'X   Reset',14,'#782259',700)
      +text(629,380,'V   Publish',14,ink,700)+text(786,380,'Gold   Cursor',14,muted,700)
      +text(16,410,'A filled band runs from an accepted request through its reply. Reset leaves the tag occupied.',15)
      +text(16,435,`Clock ${t} selected    •    ${row.states} paired states    •    Peak extra clocks ${row.worst}    •    ${failed(row)?'Fall back to eager':'Keep timeout'}`,15,muted,600)+'</svg>';
    get('burstPlot').innerHTML=svg;
    get('burstLabel').textContent='Clock '+t+' of '+end;
    get('burstReadout').textContent=details.join('   •   ');
    get('burstCmd').textContent='python3 -B examples/reset_graph.py --case '+delays.join(' ')+' '+mask;
    get('burstReason').textContent=(failed(row)?'Fewest resets exceeding the budget':'Maximum penalty example')+
      ' · X at '+resets.join(', ')+' · Extra clocks in this replay: '+(spans[1]-spans[0])+'.';
  }
  function choose(rejected) {
    select.innerHTML=resetGraph.map((r,i)=>failed(r)===rejected?
      `<option value="${i}">A ${r.delays[0]} / B ${r.delays[1]} · ${r.mask} · H ${r.h}</option>`:'').join('');
    select.value=String(rejected?featured:resetGraph.findIndex(r=>!failed(r)));
    draw(true);
  }
  get('burstFilter').onchange=()=>choose(get('burstFilter').value==='fail');
  get('burstHome').onclick=()=>{get('burstFilter').value='fail';choose(true);};
  select.onchange=()=>draw(true);
  slider.oninput=()=>draw(false);
  choose(true);
})();
