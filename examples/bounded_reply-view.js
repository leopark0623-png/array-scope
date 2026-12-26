'use strict';
(() => {
  const get=id=>document.getElementById(id);
  const pick=get('boundedCase'),slider=get('boundedEdge');
  const notes=[
    'At 93 the delayed write still holds the pair. Forwarding it saves one external read.',
    'R8 passes W7 at 80. At 85, W7 must retire even though R9 arrived at 84.',
    'R4 wins at 40. Reset at 45 cancels an extra read, delaying installation by five clocks.'
  ];
  function draw(){
    const {start,rows,times}=boundedReply.panels[pick.selectedIndex];
    const i=Number(slider.value),clock=start+i;
    let svg='<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 920 368" role="img"><title>Read priority at clock '+clock+'</title>';
    function box(x,y,w,h,c){
      svg+='<rect x="'+x+'" y="'+y+'" width="'+w+'" height="'+h+'" fill="'+c+'"/>';
    }
    function label(x,y,s,size=15,c='#fff',anchor='start'){
      svg+='<text x="'+x+'" y="'+y+'" fill="'+c+'" text-anchor="'+anchor+'" font-size="'+size+'" font-family="sans-serif">'+s+'</text>';
    }
    box(0,0,920,368,'#102f42');
    label(22,35,'One lane   /   One pass per write',21);
    label(893,34,'Clock '+clock+'   ·   Read data in teal, writes in gold',15,'#b8ddd9','end');
    label(22,73,'Clock',14,'#b8ddd9');
    box(153+i*46,51,46,199,'#a6dfda');
    rows[0].forEach((_,k)=>label(176+k*46,73,start+k,15,k===i?'#102f42':'#dbeaf0','middle'));
    const status=[];
    rows.forEach((trace,p)=>{
      const name=p?'Bounded':'Ordered',y=84+p*87;
      label(22,y+22,name,17);
      label(22,y+53,times[p]+' clocks',15,'#bbdbe5');
      trace.forEach(([arr,out,action],k)=>{
        [arr,out].forEach((v,r)=>{
          const x=155+k*46;
          const fill=v?(v[0]==='R'?'#76daca':'#ffcc87'):action==='X'?'#843754':'#20485e';
          box(x,y+r*36,42,33,fill);
          label(x+21,y+22+r*36,v||(action==='X'?'X':'·'),15,v?'#102f42':'#e0f0f5','middle');
        });
      });
      const [arr,out,action,passed]=trace[i];
      status.push(name+' · arrival '+(arr||'none')+' · retired '+(out||'none')+
        ' · event '+action+(passed.length?' · passed '+passed.join(' and '):''));
    });
    label(22,276,'Top row in each pair = arrival     /     Bottom row = retirement     /     X = reset',15,'#bbdbe5');
    box(18,294,884,55,'#164c59');
    label(33,328,notes[pick.selectedIndex],17);
    get('boundedChart').innerHTML=svg+'</svg>';
    get('boundedSummary').textContent='Clock '+clock+' — '+status.join(' | ')+'. '+notes[pick.selectedIndex];
  }
  pick.onchange=()=>{
    const panel=boundedReply.panels[pick.selectedIndex];
    slider.max=panel.rows[0].length-1;
    slider.value=panel.focus;
    draw();
  };
  slider.oninput=draw;
  pick.onchange();
})();
