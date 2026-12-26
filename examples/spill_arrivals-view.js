'use strict';
(() => {
  const get=id=>document.getElementById(id);
  function render(){
    const data=spillArrivalsData[get('arrivalCase').selectedIndex];
    const cap=get('arrivalDepth').selectedIndex;
    const {arrivals,retire,levels,start,stop,live,paused}=data;
    const peak=Math.max(...levels), fail=levels.findIndex(n=>n>cap);
    const left=arrivals[0][0]-2, right=retire[retire.length-1][0]+2;
    const step=748/(right-left+1),x=t=>145+(t-left)*step;
    const ink='#102f42', green='#70d7c5', orange='#ffd092', red='#ff9688';
    let svg='<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 920 368" role="img"><title>Partial-sum returns, peak '+peak+', capacity '+cap+'</title>';
    function rect(a,b,w,h,c){
      svg+='<rect x="'+a+'" y="'+b+'" width="'+w+'" height="'+h+'" fill="'+c+'"/>';
    }
    function label(a,b,s,size=14,c='#fff',anchor='start'){
      svg+='<text x="'+a+'" y="'+b+'" font-size="'+size+'" font-family="sans-serif" fill="'+c+'" text-anchor="'+anchor+'">'+s+'</text>';
    }
    rect(0,0,920,368,ink);
    label(21,32,'ARRAYSCOPE   /   Partial-sum responses',20);
    label(891,32,'Hold '+start+'–'+(stop-1)+'   ·   Peak '+peak+'   ·   Limit '+cap,15,'#cce6ee','end');
    rect(145,53,x(stop)-145,30,'#654830');
    rect(x(stop),53,x(right+1)-x(stop),30,'#13635e');
    label(21,73,'Producer');
    label(155,73,'Stopped',14,orange);
    label(x(stop)+8,73,'Enabled');
    label(21,112,'Arrival ID');
    label(21,204,'Waiting');
    label(21,274,'Retired ID');
    label(21,309,'Clock');
    for(let t=left;t<=right;t++){
      const cx=x(t)+step/2;
      for(const [y,list,c] of [[91,arrivals,orange],[253,retire,green]]){
        const hit=list.find(row=>row[0]===t);
        rect(x(t)+1,y,step-2,30,hit?c:'#22455b');
        if(hit)label(cx,y+21,hit[1],15,ink,'middle');
      }
      const n=levels[t];
      if(n){
        rect(x(t)+1,240-24*n,step-2,24*n,n>cap?red:green);
        label(cx,257-24*n,n,14,ink,'middle');
      }
      label(cx,309,t,13,'#cce6ee','middle');
    }
    rect(145,240-24*cap,748,1.5,'#fff');
    label(21,348,fail<0?'All responses fit':'First overflow at clock '+fail,17,fail<0?green:red);
    label(891,348,'Matrix publication with enough space   ·   Paused '+paused+'   /   Independent '+live,14,'#fff','end');
    get('arrivalChart').innerHTML=svg+'</svg>';
    get('arrivalSummary').textContent=(fail<0?'The selected capacity covers this run.':
      'Clock '+fail+' needs '+levels[fail]+' waiting entries. Only '+cap+' available.')+
      ' The first old response arrives at '+arrivals[0][0]+'. Retirement resumes at '+stop+'.';
  }
  get('arrivalCase').onchange=get('arrivalDepth').onchange=render;
  render();
})();
