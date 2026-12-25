'use strict';
(() => {
  const {pins,control,fault,commit,result}=receiverData;
  const el=k=>document.getElementById('receiver'+k);
  const x=i=>152+21.5*i;
  function draw(){
    const t=Number(el('Time').value),sparse=el('Sparse').checked;
    const svg=['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 900 350" width="900" height="350" role="img" aria-labelledby="receiverTitle"><title id="receiverTitle">Write gates during a stalled descriptor response</title>'];
    const rect=(a,b,w,h,c,r=4)=>svg.push(`<rect x="${a}" y="${b}" width="${w}" height="${h}" rx="${r}" fill="${c}"/>`);
    const text=(a,b,s,c='#e5f3f5',size=14,anchor='middle')=>svg.push(`<text x="${a}" y="${b}" font-size="${size}" font-family="Arial,sans-serif" font-weight="600" text-anchor="${anchor}" fill="${c}">${s}</text>`);
    const seen=i=>!sparse||pins[i][5];
    const errors=pins.filter((_,i)=>seen(i)&&control[i][3]!==fault[i][3]).length;
    rect(0,0,900,350,'#102f39');
    text(21,35,sparse?'Accepted replies only':'All receiver clocks','#ffffff',21,'start');
    text(874,35,errors+' visible differences',errors?'#ffb1ae':'#8ee9d4',18,'end');
    rect(x(t)-10.5,53,21,206,'#466775');
    ['Clock','Reply tag','Accepted','Control write','Faulty write'].forEach((s,i)=>text(21,78+42*i,s,'#dae7eb',15,'start'));
    pins.forEach(([reset,,, ,tag,take],i)=>{
      text(x(i),78,i,i===t?'white':'#b3cbd1',13);
      const cell=(row,value,bg,fg='#102f39')=>{
        rect(x(i)-9.5,97+42*row,19,33,bg);
        text(x(i),118+42*row,value,fg);
      };
      cell(0,reset?'R':tag<0?'–':tag,reset?'#c5baf8':tag<0?'#244753':'#c7d9e1',tag<0&&!reset?'#acc2c9':'#102f39');
      cell(1,take?'1':'0',take?'#82e6cf':'#244753',take?'#102f39':'#acc2c9');
      for(const [row,value] of [[2,control[i][3]],[3,fault[i][3]]]){
        const mismatch=row===3&&value!==control[i][3];
        if(seen(i)) cell(row,['·','L','H'][value],mismatch?'#ffaaa6':value?'#82e6cf':'#244753',value?'#102f39':'#b3cbd1');
      }
    });
    const [reset,,,,tag,take]=pins[t];
    const state=reset?'Reset':tag<0?'No reply':take?(control[t][3]?'Word accepted':'Stale reply retired'):'Reply stalled';
    text(21,294,'Clock '+t+'   /   '+state,'#ffffff',18,'start');
    text(874,294,'Both results   ['+result.join(', ')+'] at clock '+commit[1],'#c4dce3',16,'end');
    text(21,327,'R   reset       L   low word       H   high word       ·   no write       Red   early write','#b3cbd1',14,'start');
    el('At').textContent=String(t);
    el('Plot').innerHTML=svg.join('')+'</svg>';
    el('Text').textContent=state+'. '+(!seen(t)?'No write sample here. Switch to all clocks to inspect it.':
      control[t][3]!==fault[t][3]?'The faulty gate writes before the receiver has accepted the word.':
      control[t][3]?'Both gates write the same word.':'Neither gate writes.');
  }
  el('Time').oninput=el('Sparse').onchange=draw;
  for(const [button,t] of [['Old',5],['First',6],['Take',11]])
    el(button).onclick=()=>{el('Time').value=t;draw()};
  draw();
})();
