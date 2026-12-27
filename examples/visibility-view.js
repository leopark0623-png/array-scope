'use strict';
(() => {
  const get = id => document.getElementById(id);
  const missed = (s,k) => s.delays.reduce((v,[t,n]) => v+(t>k?n:0),0);
  const colors = ['#006c62','#a84714'];
  const x = t => 74+10*t;
  const y = fraction => 288-180*fraction;
  function chart(sets,k,group) {
    const text = (a,b,value,size=15,color='#19374a',weight=500,align='start') =>
      `<text x="${a}" y="${b}" fill="${color}" font-size="${size}" font-weight="${weight}" text-anchor="${align}">${value}</text>`;
    let s = `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 840 362" width="840" height="362"
      role="img" aria-label="Share of errors still hidden after a reset at two response intervals" font-family="DejaVu Sans, sans-serif">
      <rect width="840" height="362" rx="12" fill="#f4f8fa"/>`;
    s += text(24,32,'ARRAYSCOPE    /    SIMULATED BYTE SINK     •     '+(group==='pairs'?'RESET PAIRS':'DIRECTED TRIPLES'),14,'#00675d',700);
    s += text(24,70,'How many errors are still hidden?',26,'#123449',700);
    for (const p of [0,25,50,75,100]) {
      const h = y(p/100);
      s += text(64,h+5,p+'%',14,'#425968',500,'end');
      s += `<path d="M74 ${h} H574" stroke="#c9d7de"/>`;
    }
    for (let t=0;t<=50;t+=5) s += text(x(t),312,t,14,'#425968',500,'middle');
    s += text(324,342,'Clocks since the interrupted transfer reset',15,'#263f51',500,'middle');
    s += `<path d="M${x(k)} 94 V292" stroke="#173047" stroke-width="2" stroke-dasharray="4 4"/>`;
    s += text(708,107,'Through +'+k+' clocks',16,'#123449',700,'middle');
    sets.forEach((d,i) => {
      let path = 'M74 108', left=d.active;
      for (const [t,n] of d.delays) {
        left-=n;
        path+=' H'+x(t)+' V'+y(left/d.active);
      }
      const m=missed(d,k), c=colors[i];
      s += `<path d="${path} H574" stroke="${c}" stroke-width="3" fill="none" ${i?'stroke-dasharray="7 4"':''}/>
        <circle cx="${x(k)}" cy="${y(m/d.active)}" r="5" fill="${c}" stroke="white"/>`;
      s += text(708,148+i*90,(i?8:5)+'-clock interval',16,c,700,'middle');
      s += text(708,179+i*90,m+' / '+d.active+' hidden',18,c,700,'middle');
    });
    return s+'</svg>';
  }

  function render() {
    const k=Number(get('budget').value), group=get('group').value;
    const sets=[5,8].map(p=>visibilityData[p][group]);
    const period=get('period').value, run=visibilityData[period][group].longest;
    const end=run.origin+k;
    get('elapsed').textContent=String(k);
    get('curve').innerHTML=chart(sets,k,group);
    get('missing').textContent=sets.map((d,i)=>`${i?8:5}-clock service · ${missed(d,k)} of ${d.active} pending`).join('   /   ');
    get('scope').textContent=(group==='pairs'?'Each schedule tests 4,186 pairs. ':'Each schedule tests 32 triples selected to delay recovery. ')+
      'Only activated faults enter the curves. Alarms after matrix publication: '+sets.map(d=>d.after_publish).join(' and ')+'.';
    get('verdict').textContent=`Clock ${end} · ${end<run.first?'Pending':'Protocol error visible'} · First error at ${run.first} (+${run.first-run.origin})`;
    get('changes').innerHTML=run.revisions.map(([t,d])=>
      `<tr><td>${t}</td><td>${t<=end?d:'—'}</td><td>${t<=end?'Yes':'No'}</td></tr>`).join('');
    const beat = ([i,data,,fire]) => `byte ${i} (0x${data.toString(16).padStart(2,'0')}, ${fire?'accepted':'held'})`;
    get('sample').textContent=end<run.first?'Extend the capture to see the first wrong byte.':
      'Expected '+beat(run.predicted)+', observed '+beat(run.observed)+'.';
    get('cli').textContent='python3 -B examples/visibility.py --case '+period+' '+run.resets.join(' ');
  }
  get('group').onchange=get('period').onchange=get('budget').oninput=render;
  get('cover').onclick=()=>{
    get('budget').value=String(Math.max(...[5,8].map(p=>visibilityData[p][get('group').value].delays.at(-1)[0])));
    render();
  };
  render();
})();
