'use strict';
(() => {
  const {runs,extra,plans,wires}=sinkProbes;
  const el=id=>document.getElementById(id);
  const group=el('group'), fault=el('fault'), clock=el('clock');
  const names=bits=>wires.filter((name,i)=>bits&(1<<i)).join(' ')||'–';
  const checks=wires.map((_,i)=>el('w'+i));
  const selected=()=>checks.reduce((m,b,i)=>b.checked?m|(1<<i):m,0);
  const targets=[];
  for(const [set,models] of Object.entries(runs)){
    for(const [key,cases] of Object.entries(models)){
      cases.forEach((r,t)=>{
        if(r.mask && r.port===null) targets.push({set,key,t,r});
      });
    }
  }
  extra.forEach((r,t)=>targets.push({set:'bit',key:'mux',t,r}));
  function graph(bits){
    const green='#00675c', rust='#a03207', ink='#153346';
    let s='<svg xmlns="http://www.w3.org/2000/svg" width="840" height="308" viewBox="0 0 840 308" role="img" aria-label="Coverage of differences hidden from the port log">'+
      '<rect width="840" height="308" rx="14" fill="#f2f6f8"/><g font-family="DejaVu Sans,sans-serif">';
    function text(x,y,msg,color=ink,size=16,weight=400,anchor='start'){
      s+=`<text x="${x}" y="${y}" font-size="${size}" font-weight="${weight}" text-anchor="${anchor}" fill="${color}">${msg}</text>`;
    }
    function box(x,y,w,h,color){
      s+=`<rect x="${x}" y="${y}" width="${w}" height="${h}" rx="5" fill="${color}"/>`;
    }
    text(23,34,'ArrayScope   /   Sink differences detected',ink,21,700);
    text(23,62,'Recorded wires   '+names(bits),green,15,700);
    const sets=['base','other','bit'];
    const counts=sets.map((key,i)=>{
      const data=targets.filter(v=>v.set===key);
      const n=data.filter(v=>v.r.mask&bits).length;
      const y=86+i*43;
      text(23,y+17,['Workload A','Workload B','Single-bit cases'][i],ink,16,700);
      box(206,y,506,22,'#dce5e9');
      if(n) box(206,y,506*n/data.length,22,n===data.length?green:rust);
      text(814,y+17,n+' / '+data.length,ink,17,700,'end');
      return n;
    });
    text(23,243,'One case per bit',ink,16,700);
    extra.forEach((r,i)=>{
      const x=206+i*76, hit=r.mask&bits;
      box(x,218,68,50,hit?'#ceebe4':'#ffe2cd');
      text(x+34,238,'D'+i,ink,15,700,'middle');
      text(x+34,257,hit?'seen':'miss',hit?green:rust,14,700,'middle');
    });
    text(23,293,'Synthetic 8-bit trace output. Only runs with identical port and reset logs are counted.',ink,14);
    el('plot').innerHTML=s+'</g></svg>';
    el('result').textContent=checks.filter(b=>b.checked).length+' wires · '+counts.reduce((a,b)=>a+b,0)+' of '+targets.length+' hidden differences detected';
  }
  function format(v){
    if(!v) return 'Idle';
    return ((v>>8)&3)+' · 0x'+(v&255).toString(16).padStart(2,'0').toUpperCase()+
      (v&1024?' · last':'')+(v&4096?' · sent':' · held');
  }
  function show(){
    const bits=selected(), single=group.value==='bit';
    if(single) fault.value='mux';
    fault.disabled=single;
    const cases=single?extra:runs[group.value][fault.value];
    clock.max=String(cases.length-1);
    const t=Math.min(+clock.value,cases.length-1), r=cases[t];
    clock.value=String(t);
    el('position').textContent=single?'D'+t+' · first shape '+r.shape.join(' × ')+' · reset at 12':'Reset edge '+t;
    const first=r.rows.find(([,a,b])=>(a^b)&bits);
    el('story').textContent=(r.port===null?'Port and reset log matches. ':'Port mismatch at '+r.port+'. ')+
      (!r.mask?'No change at the byte sink. ':
        (first?'Selection detects a difference at '+first[0]+'. ':'Selection misses the change. '))+
      (r.accepted?'Accepted bytes or transfer times differ.':'Accepted bytes and times match.');
    el('rows').innerHTML=r.rows.map(([edge,a,b])=>{
      const d=a^b;
      return `<tr${d?' class="bad"':''}><th>${edge}${edge===r.reset?' · reset':''}</th><td>${format(a)}</td><td>${format(b)}</td><td>${names(d)}</td><td>${names(d&bits)}</td></tr>`;
    }).join('')||'<tr><td colspan="5">All byte samples match. Use the command below for the full run.</td></tr>';
    el('command').textContent='python3 examples/sink_probes.py --case '+group.value+' '+fault.value+' '+t;
    el('miss').disabled=targets.every(v=>v.r.mask&bits);
  }
  function update(){graph(selected());show();}
  function choose(bits){checks.forEach((c,i)=>c.checked=!!(bits&(1<<i)));update();}
  function jump(set,key,t){
    group.value=set;
    fault.value=key;
    clock.max=set==='bit'?'7':'91';
    clock.value=String(t);
    show();
  }
  checks.forEach(c=>c.onchange=update);
  el('none').onclick=()=>choose(0);
  el('four').onclick=()=>choose(plans.both[0]);
  el('eight').onclick=()=>choose(255);
  el('stall').onclick=()=>jump('base','mux',13);
  el('miss').onclick=()=>{
    const hit=targets.find(v=>!(v.r.mask&selected()));
    if(hit) jump(hit.set,hit.key,hit.t);
  };
  group.onchange=fault.onchange=clock.oninput=show;
  choose(plans.both[0]);
})();
