'use strict';
(() => {
  const get=id=>document.getElementById(id);
  const pick=get('recoveryCase'),record=get('recoveryRecord');
  const {witnesses,others}=recoveryData;
  const cases=[witnesses['head loss'],witnesses['head win'],others['head win'],
    others['head loss'],others['spare win'],others['spare loss']];
  const names=['Eager','Head','Spare'];
  function render(){
    const [,[first,retry,mask,resets],ids,runs]=cases[Number(pick.value)];
    const seq=Number(record.value);
    const max=Math.ceil(Math.max(...runs.map(r=>r.joint))/50)*50;
    const x=t=>110+620*t/max;
    let svg='<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 920 368" role="img">'+
      '<title>Recovery attempts for record '+seq+'</title>';
    function box(l,t,w,h,c){
      svg+='<rect x="'+l+'" y="'+t+'" width="'+w+'" height="'+h+'" fill="'+c+'"/>';
    }
    function label(l,t,s,size=15,c='#fff',anchor='start'){
      svg+='<text x="'+l+'" y="'+t+'" font-family="sans-serif" font-size="'+size+
        '" fill="'+c+'" text-anchor="'+anchor+'">'+s+'</text>';
    }
    const green='#61e1c9',gold='#ffbd78',white='#d8ecf2';
    box(0,0,920,368,'#102f42');
    label(24,36,'Record '+seq+'   /   Useful read and delivery',21);
    label(894,36,ids+' IDs   ·   Read '+first+'   ·   Retry '+retry+' clocks',16,white,'end');
    label(24,73,'Reader resets at '+resets.join(', '),16,white);
    label(894,73,'Ready mask   '+mask,16,white,'end');
    for(let k=0;k<=5;k++){
      const t=k*max/5;
      box(x(t),119,1,176,'#32596d');
      label(x(t),109,t,14,white,'middle');
    }
    label(810,109,'Issue',14,white,'end');
    label(891,109,'Deliver',14,white,'end');
    for(const t of resets)box(x(t)-1,119,2,176,'#b2a5f5');
    let rows='';
    runs.forEach((r,i)=>{
      const y=146+i*60;
      const issue=r.useful[seq],end=r.delivered[seq];
      const times=r.launches.filter(a=>a[1]===seq).map(a=>a[0]);
      label(22,y+6,names[i],17);
      box(110,y-1,620,2,'#527587');
      box(x(issue),y-5,x(end)-x(issue),10,green);
      box(x(issue)-2,y-11,4,22,green);
      box(x(end)-2,y-11,4,22,'#fff');
      for(const t of times.slice(0,-1))box(x(t)-3,y-7,6,14,gold);
      label(810,y+6,issue,18,green,'end');
      label(891,y+6,end,18,'#fff','end');
      rows+='<tr><th scope="row">'+names[i]+'</th>'+
        [times.join(', '),r.waits,r.wasted,r.stale,r.publish,r.joint].map(v=>'<td>'+v+'</td>').join('')+'</tr>';
    });
    ['Reset','Discarded issue','Useful issue to delivery','Delivery'].forEach((s,i)=>{
      const left=[24,175,399,706][i];
      box(left,326,12,12,['#b2a5f5',gold,green,'#fff'][i]);
      label(left+21,338,s,15);
    });
    get('recoveryChart').innerHTML=svg+'</svg>';
    get('recoveryRows').innerHTML=rows;
    get('recoverySummary').textContent='Record '+seq+' · '+runs.map((r,i)=>
      names[i]+' issued at '+r.useful[seq]+' and delivered at '+r.delivered[seq]).join('. ')+'.';
  }
  pick.onchange=render;
  record.oninput=render;
  render();
})();
