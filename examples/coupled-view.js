'use strict';
(() => {
  const get=id=>document.getElementById(id);
  const controls=['latency','retry','sink','resetEdge'].map(get);
  const layouts=['1 ring','1 ring + register','2 ring','2 ring + register','3 ring','8 ring'];
  function draw(){
    const [a,b,c,d]=controls.map(x=>x.selectedIndex);
    const index=((a*2+b)*3+c)*10+d;
    const [delay,retry,ready,resets,results]=coupledData[index];
    const scale=480/Math.max(...results.map(r=>r[2]));
    let svg='<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 920 412" role="img"><title>Split-K publication and trace drain in model clocks</title><rect width="920" height="412" fill="#102f42"/>';
    function label(x,y,s,size=15,color='#fff',anchor='start'){
      svg+='<text x="'+x+'" y="'+y+'" font-size="'+size+'" font-family="sans-serif" fill="'+color+'" text-anchor="'+anchor+'">'+s+'</text>';
    }
    function bar(x,y,w,color){
      svg+='<rect x="'+x+'" y="'+y+'" width="'+w+'" height="22" fill="'+color+'"/>';
    }
    label(22,33,'ARRAYSCOPE    /    Capture cost in clocks',21);
    label(897,32,'Read '+delay+'   ·   Retry '+retry+'   ·   Ready '+ready.replace(/0/g,'').length+'/'+ready.length+'   ·   Reset '+(resets.join(', ')||'off'),14,'#c7dde5','end');
    const palette=['#70d7c5','#ffb167','#a8b5ea'];
    ['Enabled clocks','Producer holds','After publication'].forEach((v,i)=>{
      bar(22+185*i,54,12,palette[i]);
      label(43+185*i,71,v,14);
    });
    label(22,108,'Storage',14,'#c7dde5');
    ['Matrix','Marker','Joint'].forEach((v,i)=>label(736+i*79,108,v,14,'#c7dde5','end'));
    results.forEach(([pub,marker,end],i)=>{
      const y=126+i*46;
      label(22,y+17,layouts[i]);
      let x=174;
      for(const [k,n] of [92,pub-92,end-pub].entries()){
        bar(x,y,n*scale,palette[k]);
        if(n*scale>32)label(x+n*scale/2,y+16,n,14,'#102f42','middle');
        x+=n*scale;
      }
      [pub,marker,end].forEach((v,j)=>label(736+j*79,y+17,v,16,'#fff','end'));
    });
    get('liveChart').innerHTML=svg+'</svg>';
    const diff=results[1][0]-results[2][0], extra=results[1][0]-results[0][0];
    get('liveSummary').textContent='Two words of storage. '+(diff===0?'Both layouts publish together.':
      (diff>0?'Two ring addresses':'One address plus a register')+' publish '+Math.abs(diff)+' clocks sooner.');
    get('liveReason').textContent=index===55?
      'The register lets job 4 issue at 33. Reset cancels it at 35. The retry returns at 60. Without the register, job 4 first issues at 36 and returns at 40.':
      'Adding a register to a one-word ring '+(extra===0?'leaves publication unchanged.':
      (extra>0?'delays':'advances')+' publication by '+Math.abs(extra)+' clocks.');
  }
  function select(values){
    controls.forEach((el,i)=>{el.selectedIndex=values[i];});
    draw();
  }
  controls.forEach(el=>{el.onchange=draw;});
  get('liveDefault').onclick=()=>select([2,0,0,0]);
  get('liveReverse').onclick=()=>select([0,1,2,5]);
  get('liveDefault').onclick();
})();
