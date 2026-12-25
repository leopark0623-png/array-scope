(() => {
  'use strict';
  const el = id => document.getElementById(id);
  const delay = el('bankDelay'), scenario = el('bankCase');
  const colors = ['#934014','#2362a1','#006956'];
  const ink = '#142d46', muted = '#46617c';
  function draw(){
    const d = +delay.value, i = +scenario.value, last = [8,9,17][i];
    const resets = i ? [8,last] : [8];
    const jobs = bankRuns[i][d-1];
    const gain = jobs[0].recovery-jobs[1].recovery;
    const summary = gain===0 ? 'Same recovery time' :
      'Two banks take '+Math.abs(gain)+(Math.abs(gain)===1?' clock':' clocks')+(gain>0?' less':' more');
    const description = jobs.map((j,k)=>(k?'Two banks':'One bank')+' recover'+(k?'':'s')+
      ' in '+j.recovery+' clocks and publish'+(k?'':'es')+' at '+j.commit+'.').join(' ');
    const step = Math.ceil(Math.max(...jobs.map(j=>j.commit))/25)*5;
    const x = t => 238+92*t/step;
    let svg = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 960 520" role="img" font-family="DejaVu Sans,sans-serif">'+
      '<title>'+summary+'</title><desc>'+description+'</desc>';
    function label(x,y,str,size=14,color=ink,weight=400,anchor='start'){
      svg += '<text x="'+x+'" y="'+y+'" font-size="'+size+'" fill="'+color+'" font-weight="'+weight+
        '" text-anchor="'+anchor+'">'+str+'</text>';
    }
    function rect(x,y,w,h,fill,r=5){
      svg+='<rect x="'+x+'" y="'+y+'" width="'+w+'" height="'+h+'" rx="'+r+'" fill="'+fill+'"/>';
    }
    rect(0,0,960,520,'#f0f5fa',12);
    label(26,31,'ARRAYSCOPE   /   SPILL MEMORY',14,colors[1],700);
    label(930,31,'Reset at '+resets.join(' and ')+'   •   Delays repeat '+d+', 1, 1',15,ink,700,'end');
    label(26,69,summary,27,ink,700);
    label(26,96,'Both publish −127. The bars run from request acceptance to memory response.',16,muted);
    label(26,129,'JOB   /   BANK   /   OP',13,muted,700);
    label(810,129,'ISSUE → END',13,muted,700,'end');
    label(930,129,'VALUE',13,muted,700,'end');
    for(let t=0;t<=step*5;t+=step) label(x(t),129,t,13,muted,700,'middle');
    jobs.forEach((j,k)=>{
      const top=141+167*k;
      rect(12,top,936,158,'white',10);
      label(26,top+25,k?'Two banks':'One bank',17,ink,700);
      label(238,top+25,j.recovery+' clocks after reset',16,ink,700);
      label(930,top+25,'Publish at '+j.commit,16,ink,700,'end');
      for(let t=0;t<=step*5;t+=step) rect(x(t),top+37,1,110,'#d6e2ef',0);
      for(const t of resets) rect(x(t)-1,top+37,2,110,'#d64b6f',0);
      j.transfers.forEach(([a,b,g,op,pos,value],n)=>{
        const y=top+50+28*n, color=colors[g];
        label(26,y+5,'J'+g,15,color,700);
        label(84,y+5,'B'+(pos/256),15,ink,700);
        label(142,y+5,op==='W'?'Write':'Read',15);
        rect(x(a),y-5,x(b)-x(a),10,color,2);
        rect(x(b)-1,y-8,3,16,color,1);
        label(810,y+5,a+' → '+b,15,ink,400,'end');
        label(930,y+5,value.toLocaleString('en-US').replace('-','−'),15,color,700,'end');
      });
    });
    label(26,489,'Pink lines mark reset edges. Clocks start at zero. Each bank reserves 1 KiB of external storage.',15,muted);
    el('bankPlot').innerHTML=svg+'</svg>';
    el('bankLabel').textContent='Repeating request delays in clocks — '+d+', 1, 1';
    el('bankStatus').textContent=description+' '+summary+'. '+[
      'The replacement writes to bank 1. Publication still waits for every outstanding response.',
      'The second reset selects bank 0 again. A pending store there blocks the new write until the next clock after retirement.',
      'If the middle job issues a store in only one run, the final read can move to a different latency slot.'
    ][i];
    el('bankCmd').textContent='python3 -B examples/spill_banks.py --delay '+d+(i?' --second '+last:'');
  }
  function show(i,d){scenario.value=String(i);delay.value=String(d);draw();}
  scenario.onchange=delay.oninput=draw;
  el('bankWin').onclick=()=>show(0,18);
  el('bankWrap').onclick=()=>show(1,12);
  el('bankLoss').onclick=()=>show(2,64);
  show(0,18);
})();
