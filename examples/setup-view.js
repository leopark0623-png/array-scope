'use strict';
(() => {
  const get = id => document.getElementById(id);
  const select = get('scenario'), clock = get('portClock');
  const names = ['Round robin', 'Request first', 'Reply first'];
  const notes = [
    'At clock 2, round robin accepts a second read. Reset at 3 leaves both tags occupied. The stale replies at 8 and 10 release the tags. Both fixed schedules leave one tag free.',
    'Only odd clocks are open. Round robin sends B at 5. Request-first reserves that slot for an unavailable reply and waits until 7 to send B.',
    'With a one-clock delay, a new request can compete with a ready reply. Look for the underlined cells. The losing direction keeps its offer unless reset intervenes.'
  ];
  const ink = '#132f48', muted = '#496277';
  const keys = {
    request:['#1d5883','A/B  Request'], reply:['#076b60','a/b  Reply'],
    stale:['#93402d','s  Stale reply'], reset:['#512e69','X  Reset'],
    missed:['#ffd184','!  Missed'], idle:['#e1e9ef','·  Idle'],
    closed:['#c4d2df','–  Closed'], run:['#f0f5f8','Compute'], done:['#114d48','V  Publish']
  };
  const dark = k => ['request','reply','stale','reset','done'].includes(k);
  function decode(e,t,mask) {
    if (!e) return ['end','','finished'];
    if (e[0]==='X') return ['reset','X','reset'];
    if (e[0]==='V') return ['done','V','publish −16,256'];
    if (e[0]!=='G') return ['run','', 'execution phase ('+e[0]+')'];
    const req = e[3]>=0, rep = e[5]>=0;
    const a = e[2]===0?'A':'B', b = e[8]===0?'a':'b';
    const offers = [req && a+' on tag '+e[3],rep && b+' on tag '+e[5]].filter(Boolean).join(' and ');
    if (mask[t%mask.length]==='0') return ['closed','–','closed'+(offers?', holding '+offers:'')];
    if (e[4]) return ['request',a,'send '+a+' on tag '+e[3]+(rep?', reply waits':''),rep];
    if (e[6]) {
      const old = e[7]!==e[1];
      return [old?'stale':'reply',old?'s':b,(old?'discard stale ':'accept ')+b+' on tag '+e[5]+(req?', request waits':''),req];
    }
    return offers?['missed','!','missed, holding '+offers]:['idle','·','no eligible transfer'];
  }

  function draw(reset) {
    const index = Number(select.value), {runs,mask,delays,resets} = setups[index];
    const n = Math.max(...runs.map(r=>r.events.length));
    clock.max = n-1;
    if (reset) clock.value = [2,5,3][index];
    const t = Number(clock.value), dx = 670/n, x = i=>157+i*dx;
    const rect = (x,y,w,h,color,r=4) =>
      `<rect x="${x}" y="${y}" width="${w}" height="${h}" rx="${r}" fill="${color}"/>`;
    const label = (x,y,s,size=15,color=ink,weight=500,anchor='start') =>
      `<text x="${x}" y="${y}" font-size="${size}" font-weight="${weight}" fill="${color}" text-anchor="${anchor}">${s}</text>`;
    let svg = '<svg xmlns="http://www.w3.org/2000/svg" width="960" height="430" viewBox="0 0 960 430" role="img" aria-label="Shared setup port, recovery from second reset to publication" font-family="DejaVu Sans,sans-serif">';
    svg += rect(0,0,960,430,'white')+label(16,34,'Shared setup port',23,ink,700)
      + label(940,33,'ARRAYSCOPE   /   SYNTHETIC CLOCKS',13,muted,700,'end')
      + label(16,62,`Read delays  ${delays.join(' / ')}     •     Service mask  ${mask}     •     Resets  ${resets.join(' and ')}     •     Recovery from clock ${resets[1]} to V`,16,muted)
      + rect(x(t)-1,82,dx+1,235,'#ffe6ad')
      + label(16,104,'Clock',14,muted,700)+label(887,104,'Recovery',14,muted,700,'middle');
    for (let i=0;i<n;i++) svg += label(x(i)+dx/2-1,104,i,13,ink,i===t?800:500,'middle');
    const details = [];
    runs.forEach(({events,span,stats,stale},j)=>{
      const y = 117+j*69;
      svg += label(16,y+22,names[j],16,ink,700)+label(887,y+24,span,24,ink,700,'middle');
      events.forEach((e,i)=>{
        const [k,s,,tie] = decode(e,i,mask);
        svg += rect(x(i),y,dx-2,34,keys[k][0])+label(x(i)+dx/2-1,y+23,s,16,dark(k)?'white':ink,700,'middle');
        if (tie) svg += rect(x(i)+5,y+28,dx-12,2,'white',0);
      });
      svg += label(16,y+53,`${stats.missed} missed   /   ${stats.idle} idle   /   ${stats.closed} closed   /   ${stale} stale replies   /   ${stats.contests} contested`,13,muted);
      details.push(names[j]+' — '+decode(events[t],t,mask)[2]);
    });
    Object.keys(keys).forEach((k,i)=>{
      const left = 16+(i%5)*186, y=332+Math.floor(i/5)*28;
      svg += rect(left,y,16,16,keys[k][0])+label(left+23,y+13,keys[k][1],14);
    });
    svg += label(16,410,'Underlined cells mark two eligible directions. Shading marks the selected clock.',14,muted)+'</svg>';
    get('portPlot').innerHTML = svg;
    get('portLabel').textContent = 'Clock '+t+' of '+(n-1);
    get('portDetail').textContent = details.join('  •  ');
    get('portNote').textContent = notes[index];
  }
  select.onchange = ()=>draw(true);
  clock.oninput = ()=>draw(false);
  draw(true);
})();
