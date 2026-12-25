'use strict';
(() => {
  const get=id=>document.getElementById('diag'+id);
  const capture=get('Case'), mode=get('Mode');
  const names={reset:'A', drop:'B', good:'Control'};
  const signals={bus:'No probes', slot:'Saved writer', reset:'Reset bit', both:'All probes'};
  const causes={'miss-reset@65':'Missed clear at 65', 'drop-upgrade@129':'Dropped swap at 129',
                healthy:'Healthy policy'};
  function show(){
    const key=capture.value, signal=mode.value, job=diagnosis[key];
    const {first,status,candidates}=job[signal];
    const bit=signal==='both'||signal==='reset';
    const slot=signal==='both'||signal==='slot';
    const rows=[
      ['Reset',65,'Read wait','0',bit?String(job.bit):null,first.wait],
      ['Replacement',129,'Saved writer','W7',slot?'W'+(first.slot?.[2]??7):null,first.slot],
      ['Reload',141,'Source','K · local',first.source?'R · memory':'K · local',first.source]
    ];
    const ink='#122f37', mint='#7be4cb', pink='#ffb6a7', muted='#b1c9cc';
    const title='Capture '+names[key]+'  /  '+signals[signal];
    const svg=['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 900 320" width="900" height="320" role="img">',
      '<title>'+title+'. '+status+'. '+candidates.map(c=>causes[c]).join(' or ')+'.</title>',
      '<rect width="900" height="320" rx="12" fill="'+ink+'"/>'];
    function label(x,y,s,size=16,color='white',bold=false){
      svg.push('<text x="'+x+'" y="'+y+'" font-family="Arial,sans-serif" font-size="'+size+
        '" font-weight="'+(bold?700:400)+'" fill="'+color+'">'+s+'</text>');
    }
    label(24,34,title,21,'white',true);
    label(460,33,job.cycles+' clocks   /   C = [ '+job.value.join(', ')+' ]',17,mint);
    ['CLOCK','DECISION','SIGNAL','EXPECTED','OBSERVED','CHECK'].forEach(
      (s,i)=>label([24,125,310,476,610,776][i],76,s,13,muted,true));
    rows.forEach(([name,t,what,want,got,diff],i)=>{
      const y=108+i*48;
      svg.push('<path d="M24 '+(y-22)+' H876" stroke="#375862"/>');
      const color=got===null?muted:diff?pink:mint;
      [t,name,what,want,got??'Hidden',got===null?'Unknown':diff?'Mismatch':'Match'].forEach(
        (s,j)=>label([24,125,310,476,610,776][j],y+6,s,17,j>=4?color:'white',j===0||j===5));
    });
    svg.push('<rect x="18" y="242" width="864" height="60" rx="8" fill="#254850"/>');
    label(35,279,status.toUpperCase(),16,status==='ambiguous'?'#ffce80':mint,true);
    label(210,279,candidates.map(c=>causes[c]).join('   or   '),20,'white',true);
    get('Plot').innerHTML=svg.join('')+'</svg>';
    const at=Object.values(first).map(row=>row[0]);
    get('Info').textContent=at.length?
      'First observed mismatch at clock '+Math.min(...at)+'. '+(candidates.length===2?
      'Both faults prevent W7 from replacing W8. The saved ID alone cannot distinguish them.':
      'The read wait bit is '+job.bit+' after reset. Only one candidate fits this fault model.'):
      'The control agrees with the guarded policy on all selected signals.';
  }
  capture.onchange=mode.onchange=show;
  get('Swap').onclick=()=>{capture.value=capture.value==='reset'?'drop':'reset';show();};
  show();
})();
