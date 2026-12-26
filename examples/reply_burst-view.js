'use strict';
(() => {
  const get=id=>document.getElementById(id);
  const reset=get('burstReset'),delay=get('burstDelay');
  const names=['Spill first','Burst 1','Burst 2','Dedicated'];
  const {panels,points}=replyBurst;
  reset.oninput=()=>{
    const {edge,times,install,mux}=panels.find(p=>p.edge===Number(reset.value));
    const x=t=>118+(t-45)*37;
    let svg='<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 920 368" role="img">'+
      '<title>Single port selections after reset '+edge+'</title>';
    function box(l,t,w,h,c){
      svg+='<rect x="'+l+'" y="'+t+'" width="'+w+'" height="'+h+'" fill="'+c+'"/>';
    }
    function label(l,t,s,size=15,c='#fff',anchor='start'){
      svg+='<text x="'+l+'" y="'+t+'" font-family="sans-serif" font-size="'+size+
        '" fill="'+c+'" text-anchor="'+anchor+'">'+s+'</text>';
    }
    box(0,0,920,368,'#102f42');
    label(24,38,'One reply per grant',23);
    label(894,37,'Reset '+edge+'   /   Grant every 5 local clocks',16,'#c1dfe6','end');
    label(24,78,'Clock',15,'#c1dfe6');
    for(let t=45;t<=65;t++){
      if(t%5===0)box(x(t),86,35,112,'#305264');
      label(x(t)+17,78,t,14,t%5===0?'#fff':'#aecad6','middle');
    }
    const notes=mux.map((rows,i)=>{
      const top=92+i*54;
      label(24,top+28,names[i+1],17);
      const grants=[];
      for(const [t,s,d,owner,ready] of rows){
        const tag=owner?'D'+d:'S'+s;
        const hue=owner?'#63dfcb':'#ffca80';
        box(x(t),top,35,46,ready?hue:owner?'#165451':'#574533');
        label(x(t)+17,top+29,tag,15,ready?'#092839':hue,'middle');
        if(ready)grants.push(tag+' at '+t);
      }
      return names[i+1]+' accepted '+grants.join(', ')+'.';
    });
    label(24,230,'S   Spill ID',16,'#ffca80');
    label(155,230,'D   Descriptor tag',16,'#63dfcb');
    label(893,230,'Only setup offers are shown',15,'#c1dfe6','end');
    names.forEach((name,i)=>{
      const l=24+i*220;
      box(l,253,210,93,i===2?'#12645f':'#20485e');
      label(l+14,279,name,17);
      label(l+14,306,'Install at '+install[i],14,'#c1dfe6');
      label(l+14,332,times[i]+' clocks total',18);
    });
    get('burstChart').innerHTML=svg+'</svg>';
    get('burstGrants').textContent='Reset '+edge+'. '+notes.join(' ');
  };
  const capture=get('burstCapture');
  capture.oninput=()=>{
    const rows=replyBurst.capture[Number(capture.value)];
    get('burstCaptureRows').innerHTML=rows.map((row,i)=>'<tr><th scope="row">'+names[2*i]+
      '</th>'+row.map(v=>'<td>'+v+'</td>').join('')+'</tr>').join('');
    const gap=i=>rows[1][i]-rows[0][i];
    const change=i=>gap(i)===0?'tied':Math.abs(gap(i))+' clocks '+(gap(i)<0?'earlier':'later');
    get('burstClocks').textContent='Burst 2 publication is '+change(2)+
      '. Joint completion is '+change(3)+'.';
  };
  capture.oninput();
  delay.oninput=()=>{
    const [d,...runs]=points.find(p=>p[0]===Number(delay.value));
    get('burstRows').innerHTML=runs.map((row,i)=>'<tr><th scope="row">'+names[i]+
      '</th>'+row.map(v=>'<td>'+v+'</td>').join('')+'</tr>').join('');
    const best=Math.min(...runs.map(r=>r[4]));
    const winners=names.filter((_,i)=>runs[i][4]===best);
    get('burstSummary').textContent='Delay '+d+' · Earliest publication in '+best+
      ' clocks. '+winners.join(' / ')+'.';
  };
  reset.oninput();
  delay.oninput();
})();
