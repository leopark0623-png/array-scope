(() => {
  'use strict';
  const el = id => document.getElementById('edge'+id);
  const colors = ['#00685e','#9f431a'];
  const labels = ['Keep pair','Third slot'];
  const text = (x,y,s,size=14,color='#15334b',weight=400) =>
    `<text x="${x}" y="${y}" font-size="${size}" fill="${color}" font-weight="${weight}">${s}</text>`;
  let curves, key;
  function render() {
    const x = Number(el('X').value), d = Number(el('D').value), mask = el('Mask').value;
    if (key !== x+':'+mask) {
      key = x+':'+mask;
      curves = [true,false].map(keep => Array.from({length:64},(_,i) => readBoundary(x,i+1,mask,keep)));
    }
    const selected = curves.map(line => line[d-1]);
    const diff = selected[0].commit-selected[1].commit;
    const loss = curves[0].findIndex((p,i) => p.commit > curves[1][i].commit)+1;
    const message = (diff === 0 ? 'Both layouts tie.' :
      labels[diff < 0 ? 0 : 1]+' wins by '+Math.abs(diff)+(Math.abs(diff)===1?' clock.':' clocks.'))+
      (loss ? ' Third slot first wins at delay '+loss+'.' : ' Third slot never wins over delays 1–64.');
    el('XLabel').textContent = 'Second reset · clock '+x;
    el('DLabel').textContent = 'Reload delay · '+d;
    const X = i => 65+i*13, Y = t => 280-(t-50)*4;
    let svg = '<svg viewBox="0 0 930 466" xmlns="http://www.w3.org/2000/svg" role="img" aria-labelledby="edgeTitle">'+
      '<title id="edgeTitle">'+message+'</title><rect width="930" height="466" fill="#f2f6fa"/>'+
      '<g font-family="DejaVu Sans,sans-serif">'+text(22,30,'Publication clock by reload delay',20,'#15334b',700)+
      text(22,55,`Resets 12 and ${x}   /   response mask ${mask}   /   28 bytes   /   synthetic model`)+
      text(663,30,labels[0],15,colors[0],700)+text(795,30,labels[1],15,colors[1],700);
    for (let t=50;t<=100;t+=10) {
      svg += text(22,Y(t)+5,t,13)+`<path stroke="#cedae2" d="M65 ${Y(t)}H884"/>`;
    }
    for (const n of [1,8,16,24,32,40,48,56,64]) svg += text(X(n-1)-7,302,n,13);
    svg += `<path stroke="#385569" stroke-dasharray="4 3" d="M${X(d-1)} 74V283"/>`;
    curves.forEach((line,j) => {
      const path = line.map((p,i) => (i ? 'H'+X(i)+'V' : 'M65 ')+Y(p.commit)).join('');
      svg += `<path d="${path}" fill="none" stroke="${colors[j]}" stroke-width="3" ${j?'stroke-dasharray="8 4"':''}/>`;
      svg += `<circle cx="${X(d-1)}" cy="${Y(selected[j].commit)}" r="${j?4:7}" fill="${colors[j]}"/>`;
    });
    svg += text(22,334,'Delay '+d,15,'#15334b',700);
    ['Issue','Due','Reply','Result','Publish'].forEach((title,i) => { svg += text(215+137*i,334,title); });
    selected.forEach((p,j) => {
      const y=361+26*j, active=p.reply!==null;
      svg += text(22,y,labels[j],15,colors[j],700);
      [active?p.candidate:'Skipped',active?p.candidate+d:'–',p.reply??'–',p.result,p.commit]
        .forEach((v,i) => { svg += text(215+137*i,y,v,15,colors[j],700); });
    });
    el('Plot').innerHTML = svg+text(22,435,message,16,'#15334b',700)+'</g></svg>';
    const live = selected[0].final[1];
    el('Summary').textContent = message + ' With the pair retained, the first new reload issues at ' +
      live[0] + ' and returns at ' + live[1] + '.' +
      (selected[0].reply === null ? ' Reset suppresses the old reload.' :
       ' The earlier job’s reload returns at ' + selected[0].reply + '.');
    el('Cmd').textContent = `python3 examples/pair_replay.py --read --second ${x} --mask ${mask} --delay ${d} --keep`;
  }
  function preset(delay) {
    el('X').value='31';
    el('D').value=String(delay);
    el('Mask').value='0001';
    render();
  }
  el('Loss').onclick=()=>preset(46);
  el('Tie').onclick=()=>preset(20);
  el('X').oninput=el('D').oninput=el('Mask').onchange=render;
  render();
})();
