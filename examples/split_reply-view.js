'use strict';
(() => {
  const get=id=>document.getElementById(id);
  const pick=get('splitCase'),slider=get('splitEdge');
  function draw(){
    const {rows,times,start}=splitReply.panels[pick.selectedIndex];
    const i=Number(slider.value);
    const step=748/rows.length;
    let svg='<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 920 368" role="img"><title>Split replies at clock '+(start+i)+'</title>';
    function box(x,y,w,h,c){
      svg+='<rect x="'+x+'" y="'+y+'" width="'+w+'" height="'+h+'" fill="'+c+'"/>';
    }
    function label(x,y,s,size=15,c='#fff',anchor='start'){
      svg+='<text x="'+x+'" y="'+y+'" fill="'+c+'" text-anchor="'+anchor+'" font-size="'+size+'" font-family="sans-serif">'+s+'</text>';
    }
    box(0,0,920,368,'#102f42');
    label(22,33,'Partial sums   /   Two read credits',20);
    label(891,33,'Clock '+(start+i)+'   ·   Post-edge state',16,'#a6dfda','end');
    ['Clock','Arrival','ACKs held','Reads held','First read','Retirement'].forEach((s,r)=>label(22,70+r*34,s));
    rows.forEach(([arr,a,n,head,out],k)=>{
      const x=144+k*step;
      if(k===i) box(x,49,step,203,'#a6dfda');
      [start+k,arr,a,n,head<0?'':'R'+head,out].forEach((v,r)=>{
        const highlight=r>0&&v;
        const color=r===2||String(v).startsWith('W')?'#ffcc87':'#76daca';
        box(x+1,51+r*34,step-2,30,highlight?color:'#20485e');
        label(x+step/2,71+r*34,v||'·',14,highlight?'#102f42':'#e0f0f5','middle');
      });
    });
    label(22,285,'Matrix publication in elapsed clocks',15,'#bbdbe5');
    ['Shared 1','Split 1','Split 2','Shared 4'].forEach((s,k)=>{
      const x=22+k*220;
      box(x,300,211,48,k===2?'#12645f':'#20485e');
      label(x+12,330,s);
      label(x+197,331,times[k],21,'#fff','end');
    });
    get('splitChart').innerHTML=svg+'</svg>';
    const [arr,a,n,head,out]=rows[i];
    const note=['Read 4 belongs to the old job. It drains before live read 10.',
      'Read 8 arrives at 85. Writes take grants 87 and 88. The read retires at 98.',
      'All four writes retain their own slots while the producer is stopped.',
      'Read 4 remains outstanding until 98, beyond this window. Newer reads return first.'];
    get('splitSummary').textContent='Clock '+(start+i)+' · Arrival '+(arr||'none')+
      ' · Retired '+(out||'none')+' · Waiting ACKs '+a+' · Waiting reads '+n+
      ' · First read '+(head<0?'none':head)+'. '+note[pick.selectedIndex];
  }
  pick.onchange=()=>{
    slider.max=splitReply.panels[pick.selectedIndex].rows.length-1;
    slider.value=[4,4,8,2][pick.selectedIndex];
    draw();
  };
  slider.oninput=draw;
  pick.onchange();
})();
