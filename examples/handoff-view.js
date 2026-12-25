'use strict';
(() => {
  const get=id=>document.getElementById('handoff'+id);
  const time=get('Time');
  const colors=['','#ffcb86','#77dfca'];
  const modes=['Overlap','Drain'];
  function show(){
    const t=Number(time.value);
    const [,a,b]=handoffs.find(row=>row[0]===t);
    const same=a[0]===b[0];
    const note=same?'Same job':'Different jobs';
    const width=760/handoffs.length;
    const x=clock=>118+(clock-handoffs[0][0])*width;
    const svg=['<svg xmlns="http://www.w3.org/2000/svg" width="900" height="350" viewBox="0 0 900 350" role="img">',
      '<title>Second reset at '+t+'. '+note+'. Overlap publishes job '+a[0]+', drain publishes job '+b[0]+'.</title>',
      '<rect width="900" height="350" rx="12" fill="#102e37"/>'];
    function label(x,y,s,size=16,color='white',weight=400){
      svg.push('<text x="'+x+'" y="'+y+'" font-family="Arial,sans-serif" font-size="'+size+
               '" font-weight="'+weight+'" fill="'+color+'">'+s+'</text>');
    }
    label(22,33,'Which job reaches the consumer?',21,'white',700);
    label(571,32,'Job 2  /  2 × 2',16,colors[2],700);
    label(751,32,'Job 1  /  1 × 3',16,colors[1],700);
    modes.forEach((mode,i)=>{
      label(22,80+i*33,mode,16,'white',700);
      for(const row of handoffs){
        const y=61+33*i;
        svg.push('<rect x="'+x(row[0])+'" y="'+y+'" width="'+(width-1)+'" height="24" rx="1" fill="'+colors[row[i+1][0]]+'"/>');
      }
    });
    svg.push('<rect x="'+(x(t)-2)+'" y="56" width="'+(width+3)+'" height="67" fill="none" stroke="white" stroke-width="2"/>');
    label(22,148,'Reset clock',14,'#c4d8d9');
    for(const v of [66,80,95,110,125,140,152,160]) label(x(v)-7,148,v,14,'#c4d8d9');
    label(22,192,'Clock '+t+'   /   '+note,20,same?'white':'#ffcb86',700);
    const columns=[22,167,352,520,730];
    ['POLICY','PUBLISHED','COMMIT CLOCK','DISCARDED','JOB 1 WAITS'].forEach(
      (s,i)=>label(columns[i],228,s,13,'#c4d8d9',700));
    [a,b].forEach(([id,clock,bytes,wait],i)=>{
      const y=260+i*47;
      svg.push('<path d="M22 '+(y-19)+' H878" stroke="#3c5d65"/>');
      [modes[i],'Job '+id,clock,bytes+' B',wait+' clocks'].forEach(
        (s,j)=>label(columns[j],y+9,s,18,j===1?colors[id]:'white',j===1?700:400));
    });
    get('At').textContent=String(t);
    get('Plot').innerHTML=svg.join('')+'</svg>';
    get('Text').textContent=same?
      'Both publish job '+a[0]+'. '+(a[1]===b[1]?'They finish together.':
      (a[1]<b[1]?'Overlap':'Drain')+' finishes '+Math.abs(a[1]-b[1])+' clocks earlier.') :
      'Overlap has already published job 1. Drain encounters reset and publishes job 2. Comparing these times as a speedup would mix different results.';
  }
  time.oninput=show;
  for(const [id,t] of [['Tie',151],['Split',152],['End',160]]){
    get(id).onclick=()=>{time.value=String(t);show();};
  }
  show();
})();
