'use strict';
(() => {
  const el=id=>document.getElementById('spHold'+id);
  const one=el('One'),two=el('Two'),grid=el('Grid');
  const ink='#112f42',sky='#a8c7d8',mint='#87edd0',gold='#ffbd78',white='#f4fbff';
  const text=(x,y,t,size=15,color=white,anchor='start')=>
    '<text x="'+x+'" y="'+y+'" font-size="'+size+'" fill="'+color+'" text-anchor="'+anchor+'">'+t+'</text>';
  const box=(x,y,w,h,fill,stroke='none')=>
    '<rect x="'+x+'" y="'+y+'" width="'+w+'" height="'+h+'" rx="5" fill="'+fill+'" stroke="'+stroke+'" stroke-width="2"/>';
  function render(){
    const i=+one.value,j=+two.value,k=8*(i-1)+j-1;
    const runs=splitStudy.cases.map(group=>group[k]);
    const msg=(i===j?'One hold on reply '+i:'One clock on reply '+i+', two on reply '+j)+
      '. Joint finish with two slots is '+runs[0].joint+' clocks. With one extra word it is '+runs[1].joint+'.';
    el('Comparison').textContent=msg;
    let svg='<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 880 474" role="img" aria-labelledby="spHoldCaption">'+
      '<title id="spHoldCaption">'+msg+'</title>'+box(0,0,880,474,ink)+'<g font-family="DejaVu Sans,sans-serif">'+
      text(22,34,'Joint clocks · two slots',20)+text(230,70,'Two-clock reply',15,sky,'middle')+
      text(443,34,'Selected placement',20)+text(854,34,'Start 48',15,sky,'end');
    svg+='<g transform="translate(23 265) rotate(-90)">'+text(0,0,'One-clock reply',15,sky,'middle')+'</g>';
    for(let a=0;a<8;a++){
      svg+=text(49,133+36*a,a+1,15,sky,'middle')+text(85+42*a,99,a+1,15,sky,'middle');
      for(let b=0;b<8;b++){
        const n=8*a+b,v=splitStudy.cases[0][n].joint,x=66+42*b,y=112+36*a;
        svg+='<g data-cell="'+n+'" style="cursor:pointer">'+
          '<title>Row '+(a+1)+', column '+(b+1)+' · '+v+' clocks</title>'+
          box(x,y,38,31,v>148?'#73432b':a===b?'#285369':'#164749',n===k?white:'none')+
          text(x+19,y+21,v,14,v>148?gold:a===b?white:mint,'middle')+'</g>';
      }
    }
    svg+=text(22,435,'Diagonal = one hold',14,sky)+text(400,435,'Amber = over 148',14,gold,'end');
    const cols=[681,806];
    svg+=text(cols[0],91,'Two slots',15,sky,'middle')+text(cols[1],91,'+ one word',15,sky,'middle');
    const rows=[['Blocked edges',r=>r.held.join(' · ')],['Read 6 granted',r=>r.grants[5]],
      ['Read 6 accepted',r=>r.accepted[5]],['Trace 4 delivered',r=>r.deliveries[3]],
      ['Trace 8 delivered',r=>r.deliveries[7]],['Peer finish',r=>r.peer],['Joint finish',r=>r.joint]];
    rows.forEach(([name,get],idx)=>{
      const y=110+idx*43;
      svg+=box(433,y,430,38,idx===6?'#254d60':'#18394c')+text(444,y+25,name,15);
      runs.forEach((r,m)=>{svg+=text(cols[m],y+25,get(r),idx===0?14:16,
        idx===6?(r.joint>148?gold:mint):white,'middle');});
    });
    svg+=text(443,435,'Delays 5 5 5 6 5 6 5 5   ·   Resets 29 and 84',14,sky);
    grid.innerHTML=svg+'</g></svg>';
  }
  function choose(k){
    one.value=String(1+Math.floor(k/8));
    two.value=String(1+k%8);
    render();
  }
  grid.onclick=event=>{
    const cell=event.target.closest('[data-cell]');
    if(cell) choose(Number(cell.getAttribute('data-cell')));
  };
  one.onchange=two.onchange=render;
  el('Example').onclick=()=>choose(11);
  render();
})();
