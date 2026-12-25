'use strict';
(() => {
  const {events,control,fault,commit,output}=shadowCapture;
  const el=id=>document.getElementById('shadow'+id);
  const ink='#12353e',muted='#48656b',green='#00685d',red='#a3283a';
  const reasons=[
    'Job 0 requests its first word on tag 0.',
    'Reset cancels job 0. Its outstanding request still owns tag 0.',
    'Job 1 uses the other tag for its first word.',
    'Both tags are occupied. The second word has to wait.',
    'Job 0 returns [1, 3]. Release tag 0 but keep the shadow write disabled.',
    'Tag 0 is free again. Job 1 requests its second word.',
    'Job 1 writes [1, 3]. This would overwrite any stale first word.',
    'The reused tag now belongs to job 1. Its second word carries [2, 2].',
    'Job 1 installs the layout. Both runs publish the same two outputs.'
  ];
  let visible=true;
  function draw(){
    const t=Number(el('Time').value);
    const x=i=>205+i*79;
    const parts=['<svg xmlns="http://www.w3.org/2000/svg" width="900" height="350" viewBox="0 0 900 350" role="img" aria-labelledby="shadowTitle"><title id="shadowTitle">Tag reuse across reset and shadow register enables</title>'];
    function rect(a,b,w,h,color,r=6){
      parts.push(`<rect x="${a}" y="${b}" width="${w}" height="${h}" rx="${r}" fill="${color}"/>`);
    }
    function text(a,b,s,color=ink,size=15,anchor='middle',weight=600){
      parts.push(`<text x="${a}" y="${b}" text-anchor="${anchor}" font-family="Arial,sans-serif" font-size="${size}" font-weight="${weight}" fill="${color}">${s}</text>`);
    }
    rect(0,0,900,350,'#f1f6f4');
    text(21,32,'Descriptor setup',ink,21,'start',700);
    text(875,30,'Both runs   /   ['+output.join(', ')+'] at clock '+commit[1],muted,16,'end');
    rect(x(t)-37,48,74,244,'#d5e5e5');
    ['Clock','Request','Reply','Control write','Faulty write'].forEach((label,i)=>
      text(21,72+i*50,label,i===0?muted:ink,16,'start'));
    const sample=(rows,i)=>visible ? (rows.find(r=>r[0]===i)?.[1] ?? '–') : '?';
    events.forEach((e,i)=>{
      if(t===i) rect(x(i)-32,51,64,30,ink);
      text(x(i),72,i,t===i?'white':muted);
      const special=e[0]!=='G';
      const request=special?(e[0]==='X'?'Reset':'Install'):e[4]?'Tag '+e[3]:'–';
      const reply=!special && e[6]?'Tag '+e[5]:'–';
      const a=sample(control,i),b=sample(fault,i);
      [request,reply,a,b].forEach((v,j)=>{
        const warn=j===3 && a!==b,old=j===1 && !special && e[6] && e[7]!==e[1];
        const empty=v==='–'||v==='?';
        rect(x(i)-32,99+j*50,64,35,warn?'#fcd9d9':old?'#ffe4ab':empty?'#ffffff':special?'#dde7f6':'#c7ede1');
        text(x(i),122+j*50,v,warn?red:empty?muted:special||old?ink:green);
      });
    });
    const mismatch=visible && sample(control,t)!==sample(fault,t);
    text(21,326,'Clock '+t+'   /   '+(!visible?'Write enables hidden':mismatch?'Stale write detected':
      events[t][0]==='G' && events[t][6]?'Both writes enabled':'No accepted reply'),mismatch?red:ink,17,'start');
    text(875,326,'0  hold     ·     1  write',muted,15,'end');
    parts.push('</svg>');
    el('At').textContent=String(t);
    el('Plot').innerHTML=parts.join('');
    el('Text').textContent=reasons[t]+(!visible?' The bus alone cannot distinguish the runs.':
      mismatch?' Only the injected fault writes this word.':'');
  }
  el('Time').oninput=draw;
  for(const [id,t] of [['Reset',1],['Old',4],['Reuse',5]])
    el(id).onclick=()=>{el('Time').value=t;draw()};
  el('Toggle').onclick=()=>{
    visible=!visible;
    el('Toggle').setAttribute('aria-pressed',String(visible));
    draw();
  };
  draw();
})();
