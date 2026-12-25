'use strict';
(() => {
  const el = id => document.getElementById(id);
  const presets = ['1111000'.repeat(4),'1'.repeat(16)+'0'.repeat(12)];
  const source = [5,12,19,26,33,40,47,54];
  function simulate(ready,depth,beats,hold) {
    // Outstanding beats include a partially transmitted head.
    let debt=0, stall=0, peak=0, i=0;
    const lost=[], trace=[];
    for(let t=0;t<61+stall || debt;t++) {
      if(debt && ready(t)) debt--;
      let event='';
      if(i<source.length && t===source[i]+stall) {
        if(debt+beats<=depth*beats) { debt+=beats; i++; event='in'; }
        else if(hold) { stall++; event='stall'; }
        else { lost.push(++i); event='lost'; }
      }
      const level=Math.ceil(debt/beats);
      peak=Math.max(peak,level);
      trace.push([level,event]);
    }
    return {stats:[61+stall,trace.length,peak,lost],trace};
  }
  function draw() {
    const mask=el('mask').value, phase=Number(el('phase').value), depth=Number(el('slots').value);
    el('offset').textContent=String(phase);
    if(!/^[01]{28}$/.test(mask)||!mask.includes('1')){
      el('status').textContent='Use exactly 28 binary digits including at least one grant.';
      el('chart').innerHTML=el('summary').textContent=el('rows').innerHTML='';
      return;
    }
    const ready=t=>mask[(t+phase)%28]==='1';
    const mode=presets.indexOf(mask);
    el('status').textContent='';
    const runs=[];
    for(const format of ['raw','packed']) for(const policy of ['drop','hold']){
      const run=simulate(ready,depth,format==='raw'?4:1,policy==='hold');
      const key=[mode,format,policy,depth].join('-');
      if(mode>=0 && JSON.stringify(run.stats)!==JSON.stringify(captureData[key][phase]))
        throw Error('Preset disagrees with C++ replay');
      runs.push({...run,label:format+' / '+policy});
    }
    const end=Math.max(...runs.map(r=>r.trace.length));
    const width=Math.max(900,210+7*end), step=(width-210)/end;
    const svg=['<svg xmlns="http://www.w3.org/2000/svg" width="'+width+'" height="355" viewBox="0 0 '+width+' 355" style="min-width:'+width+'px" role="img"><title>Trace buffer occupancy after each edge</title>'];
    const rect=(x,y,w,h,c)=>svg.push('<rect x="'+x+'" y="'+y+'" width="'+w+'" height="'+h+'" fill="'+c+'"/>');
    const text=(x,y,s,size=15,c='#eef7fa')=>svg.push('<text x="'+x+'" y="'+y+'" font-weight="600" font-family="Arial,sans-serif" font-size="'+size+'" fill="'+c+'">'+s+'</text>');
    const x=t=>175+t*step;
    rect(0,0,width,355,'#102f39');
    const grants=mask.split('1').length-1;
    text(20,30,depth+(depth===1?' slot':' slots')+' · '+grants+(grants===1?' grant':' grants')+' / 28 clocks · phase '+phase,19);
    text(20,70,'Consumer ready');
    for(let t=0;t<end;t++){
      rect(x(t),57,step-1,14,ready(t)?'#98c9fa':'#274451');
      if(t%7===0)text(x(t),50,t,11,'#bdd4df');
    }
    const colors={in:'#83e4cd',stall:'#ffc761',lost:'#ff897f'};
    runs.forEach(({label,trace},j)=>{
      const y=128+j*56;
      text(20,y-10,label,16);
      trace.forEach(([level,event],t)=>{
        const h=level*29/depth;
        rect(x(t),y-29,step-1,29,'#223f4a');
        rect(x(t),y-h,step-1,h,'#548d98');
        if(event)rect(x(t),y-39,step-1,7,colors[event]);
      });
    });
    ['Occupancy','Accepted','Dropped','Stalled'].forEach((name,i)=>{
      rect(20+185*i,325,13,13,['#548d98',colors.in,colors.lost,colors.stall][i]);
      text(42+185*i,337,name);
    });
    el('chart').innerHTML=svg.join('')+'</svg>';
    el('rows').innerHTML=runs.map(({label,stats:[n,total,peak,lost]})=>
      '<tr>'+[label,peak,lost.join(', ')||'None',n-61,n,total].map(v=>'<td>'+v+'</td>').join('')+'</tr>').join('');
    el('summary').textContent='Raw hold adds '+(runs[1].stats[0]-61)+' source clocks. Packed hold adds '+(runs[3].stats[0]-61)+'.';
  }
  el('phase').oninput=el('slots').onchange=draw;
  el('mask').oninput=()=>{el('preset').value='custom';draw();};
  el('preset').onchange=()=>{
    if(el('preset').value!=='custom') el('mask').value=presets[el('preset').value];
    draw();
  };
  el('reset').onclick=()=>{
    el('slots').value='2';el('phase').value='0';el('preset').value='1';
    el('preset').onchange();
  };
  el('reset').onclick();
})();
