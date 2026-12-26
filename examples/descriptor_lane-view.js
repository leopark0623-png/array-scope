'use strict';
(() => {
  const get=id=>document.getElementById(id);
  const loss=get('laneLoss'),delay=get('laneDelay');
  const {losses,points}=descriptorLane;
  loss.oninput=()=>{
    const [[reset,mask,,w,r],times,installs,overlap]=losses[Number(loss.value)-1];
    times.forEach((t,k)=>get('lane'+k).textContent=String(t));
    get('laneCase').textContent='Case '+loss.value+' / '+losses.length+' · Reset '+reset+
      ' · Mask '+mask+' · New write/read delays '+w+'/'+r+
      '. With bounded priority the second port accepts both replies at '+
      overlap[1].join(' and ')+'. Installation moves from '+installs[1]+' to '+installs[3]+'.';
  };
  delay.oninput=()=>{
    const [d,a,b]=points[Number(delay.value)-32];
    const x=t=>66+(t-32)*25.5,y=v=>216-6.5*v;
    const gain=row=>row[1][4]-row[2][4];
    const saved=a[4]-b[4];
    let svg='<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 920 368" role="img">'+
      '<title>Publication savings for write latency '+d+'</title>';
    function box(l,t,w,h,c){
      svg+='<rect x="'+l+'" y="'+t+'" width="'+w+'" height="'+h+'" fill="'+c+'"/>';
    }
    function label(l,t,s,size=15,c='#fff',anchor='start'){
      svg+='<text x="'+l+'" y="'+t+'" font-family="sans-serif" font-size="'+size+
        '" fill="'+c+'" text-anchor="'+anchor+'">'+s+'</text>';
    }
    box(0,0,920,368,'#102f42');
    label(24,34,'Clocks saved by a dedicated descriptor port',21);
    label(891,34,'Two resets   /   Bounded read priority',15,'#b8ddd9','end');
    for(let v=0;v<=20;v+=5){
      box(56,y(v),836,1,'#426175');
      label(42,y(v)+5,v,14,'#bed8de','end');
    }
    for(const row of points){
      const t=row[0],s=gain(row);
      box(x(t)-9,y(s)-2,18,2+6.5*s,t===d?'#ffce81':'#63cfc4');
      if(t%4===0)label(x(t),240,t,14,'#dceaf1','middle');
    }
    box(x(d)-1,66,2,150,'#ffce81');
    label(x(d),60,d,16,'#ffce81','middle');
    label(460,264,'First write latency (clocks)',15,'#bed8de','middle');
    const fields=[['Setup lead',a[0]-b[0]],['Address stalls',b[3]],['Clocks saved',saved]];
    fields.forEach(([name,value],k)=>{
      const l=22+k*295;
      box(l,285,284,61,k===2?'#12645f':'#20485e');
      label(l+15,322,name,16);
      label(l+266,324,value,23,'#fff','end');
    });
    get('laneChart').innerHTML=svg+'</svg>';
    get('laneSummary').textContent='Latency '+d+' · Publication '+a[4]+' → '+b[4]+
      ' clocks. With two ports the job installs at '+b[0]+', the old write retires at '+
      b[1]+' and the replacement write issues at '+b[2]+'.';
  };
  loss.oninput();
  delay.oninput();
})();
