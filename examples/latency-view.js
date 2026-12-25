(() => {
  'use strict';
  const el = id => document.getElementById(id);
  const slider=el('latD'), mask=el('latMask');
  const ink='#122943', blue='#275999', teal='#006858', gray='#485e76';
  const names=['Issue order','Baseline replay','Slow job 0 write','Slow jobs 0 + 1 writes'];
  const delta = n => n>0?'+'+n:String(n).replace('-','−');
  function draw(){
    const d=+slider.value, ack=mask.value, rows=latencyRuns[ack][d-1];
    const gaps=rows.map(([a,b])=>b[0]-a[0]);
    const message='Two banks minus one, in clocks. '+names.map((n,i)=>n+' '+delta(gaps[i])).join(', ')+'.';
    const limit=Math.ceil(Math.max(...rows.flat().map(j=>j[0]))/20)*20;
    let svg='<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 960 500" role="img" font-family="DejaVu Sans,sans-serif">'+
      '<title>What changes when memory delays follow the job?</title><desc>'+message+'</desc>';
    function box(x,y,w,h,c,r=4){
      svg+='<rect x="'+x+'" y="'+y+'" width="'+w+'" height="'+h+'" fill="'+c+'" rx="'+r+'"/>';
    }
    function label(x,y,s,size=15,c=ink,weight=400,anchor='start'){
      svg+='<text x="'+x+'" y="'+y+'" fill="'+c+'" font-size="'+size+'" font-weight="'+weight+'" text-anchor="'+anchor+'">'+s+'</text>';
    }
    box(0,0,960,500,'#f0f5fa',12);
    label(24,32,'ARRAYSCOPE    /    DELAY ASSIGNMENT',14,blue,700);
    label(934,32,'D = '+d+'    •    Mask '+ack+'    •    Resets 8 and 17',15,ink,700,'end');
    label(24,72,'What changes when memory delays follow the job?',26,ink,700);
    label(24,103,'Absolute clocks',14,gray);
    label(240,103,'Publish',14,gray,700);
    label(621,103,'Job 1 write end',14,gray,700,'middle');
    label(783,103,'Job 2 read',14,gray,700,'middle');
    label(898,103,'Δ clocks',14,gray,700,'middle');
    rows.forEach((pair,i)=>{
      const y=114+80*i;
      box(12,y,936,74,'white',8);
      label(24,y+42,names[i],15,ink,700);
      pair.forEach(([t,a,b,w],k)=>{
        const cy=y+23+29*k, color=k?teal:blue;
        box(240,cy-7,260,14,'#eaf0f6');
        box(240,cy-7,260*t/limit,14,color);
        label(539,cy+5,t,15,color,700,'end');
        label(621,cy+5,w===null?'—':w,15,color,600,'middle');
        label(783,cy+5,a+' → '+b,15,color,600,'middle');
      });
      label(898,y+44,delta(gaps[i]),21,gaps[i]>0?'#a1451a':ink,700,'middle');
    });
    box(25,451,14,14,blue); label(48,464,'One bank',15,blue,700);
    box(174,451,14,14,teal); label(197,464,'Two banks',15,teal,700);
    label(935,464,'Δ = two banks − one bank. A dash marks a write that never issued.',15,gray,400,'end');
    el('latPlot').innerHTML=svg+'</svg>';
    el('latValue').textContent='Long delay D in clocks — '+d;
    el('latText').textContent=message+' The final sum is −127 in every run.';
    el('latCmd').textContent='python3 -B examples/job_latency.py --second 17 --delay '+d+' --mask '+ack;
  }
  function show(d){mask.value='1';slider.value=String(d);draw();}
  slider.oninput=mask.onchange=draw;
  el('latHome').onclick=()=>show(64);
  el('latShort').onclick=()=>show(2);
  show(64);
})();
