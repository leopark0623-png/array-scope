(() => {
  'use strict';
  const el = id => document.getElementById(id);
  const sink = el('sinkMask'), slider = el('secondReset');
  const names = ['Eager', 'Timeout 2'];
  const limits = () => commitWindow.traces[sink.value].at(-1).map(j => j.commit[1]);
  const number = n => n.toLocaleString('en-US').replace('-', '−');
  const ink = '#152c45', green = '#006858', pink = '#aa3051', blue = '#27579b';
  const colors = {G:'#dee7ef', X:pink, w:'#ffd481', V:green, C:'#4c4d9f'};
  function draw() {
    const x = Number(slider.value), ready = sink.value;
    const jobs = commitWindow.traces[ready][x-2];
    const split = jobs[0].commit[0] !== jobs[1].commit[0];
    const title = split ? 'Different jobs reach the consumer' : 'Both publish job '+jobs[0].commit[0];
    const desc = jobs.map((j,i) => names[i]+' delivers '+number(j.value)+' at clock '+j.commit[1]+
      ' and discards '+j.discarded+' staged bytes.').join(' ');
    let svg = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 960 410" role="img" font-family="DejaVu Sans,sans-serif">'+
      '<title>'+title+'</title><desc>'+desc+'</desc>';
    function box(x,y,w,h,c,r=4) {
      svg += '<rect x="'+x+'" y="'+y+'" width="'+w+'" height="'+h+'" rx="'+r+'" fill="'+c+'"/>';
    }
    function label(x,y,str,size=15,color=ink,weight=400,anchor='start') {
      svg += '<text x="'+x+'" y="'+y+'" font-size="'+size+'" fill="'+color+'" font-weight="'+weight+
        '" text-anchor="'+anchor+'">'+str+'</text>';
    }
    const pos = t => 38+26*t;
    box(0,0,960,410,'#f5f8fc',12);
    label(28,33,'ARRAYSCOPE   /   SCALAR OUTPUT',14,blue,700);
    label(932,33,'Reset at 1 and '+x+'   •   Ready mask '+ready,15,ink,700,'end');
    label(28,73,title,28,ink,700);
    const [a,b] = limits();
    label(28,103,'Without the second reset, eager transfers at '+a+' and timeout 2 at '+b+'.',16);
    box(pos(x)-13,114,26,78,'#ffe0e6');
    box(pos(x)-13,243,26,49,'#ffe0e6');
    for(let t=0;t<35;t++) {
      if(t===x || (!(t%2) && Math.abs(t-x)>1))
        label(pos(t),135,t,13,t===x?pink:ink,700,'middle');
    }
    jobs.forEach((j,i) => {
      const y=150+100*i;
      box(26,y,908,35,'#ebf0f6');
      Array.from(j.line).forEach((op,t) => {
        box(pos(t)-12,y,24,35,colors[op] || blue);
        label(pos(t),y+23,op,15,'Gw'.includes(op)?ink:'white',700,'middle');
      });
      label(28,y+61,names[i],17,ink,700);
      label(165,y+61,'Job '+j.commit[0]+'   /   '+number(j.value),18,j.commit[0]===1?blue:green,700);
      label(438,y+61,'Delivered at clock '+j.commit[1],16);
      label(930,y+61,j.discarded+' staged bytes discarded',15,ink,400,'end');
    });
    label(28,351,'G  Setup',14,ink,700);
    label(146,351,'X  Reset',14,pink,700);
    label(266,351,'I A B T M  Execute',14,blue,700);
    label(489,351,'C  Stage',14,colors.C,700);
    label(616,351,'w  Wait',14,'#895609',700);
    label(742,351,'V  Transfer',14,green,700);
    label(28,389,'Synthetic C++ trace   /   Clock 0–34   /   Blank cells follow a completed transfer. Reset wins on a tie.',15);
    el('commitPlot').innerHTML=svg+'</svg>';
    el('secondLabel').textContent='Second reset at clock '+x;
    el('commitStatus').textContent=title+'. '+desc+(split?' Comparing these latencies would mix different jobs.':'');
    const row = commitWindow.summary.find(s => s.ready===ready);
    el('commitSummary').textContent='Across 90 settings, '+row.over+' exceed the three-clock budget for the same job. '+
      row.splits+' can publish different jobs for some reset sequence.';
    el('commitCmd').textContent='python3 -B examples/commit_window.py --reset '+x;
  }
  function move(t) {slider.value=String(t); draw();}
  sink.value='1';
  sink.onchange=slider.oninput=draw;
  el('onFire').onclick=()=>move(Math.min(...limits()));
  el('pastFire').onclick=()=>move(Math.min(...limits())+1);
  el('pastBoth').onclick=()=>move(Math.max(...limits())+1);
  move(16);
})();
