(() => {
  'use strict';
  const get = id => document.getElementById(id);
  const reset = get('resetAt'), cursor = get('releaseTime');
  const offer = ([kind,p,s,owner]) =>
    kind === 'X' ? 'RST' : owner === 1 ? 'P'+p : owner === 0 ? 'S'+s : 'idle';
  const transfer = row => row[4] ? offer(row) : '';
  function draw() {
    const [a,b] = laneResets[reset.value];
    const i = Number(cursor.value)-14;
    const first = f => a.rows.findIndex((row,k) => f(row) !== f(b.rows[k]));
    const selection = first(offer), acceptance = first(transfer);
    for (const [button,k] of [['jumpOwner',selection], ['jumpAck',acceptance]]) {
      get(button).disabled = k < 0;
      get(button).onclick = () => {
        if (k >= 0) { cursor.value = k+14; draw(); }
      };
    }

    const name = reset.value == -1 ? 'No reset' : 'Reset at clock '+reset.value;
    const summary = selection < 0 ? 'Matching offers and transfers' :
      'Offers differ at '+(14+selection)+'   /   Transfers differ at '+(14+acceptance);
    const label = (x,y,size,content,color='#e5eff2',align='start',weight=400) =>
      `<text x="${x}" y="${y}" font-size="${size}" text-anchor="${align}" fill="${color}" font-weight="${weight}">${content}</text>`;
    const box = (x,y,w,h,fill) =>
      `<rect x="${x}" y="${y}" width="${w}" height="${h}" rx="6" fill="${fill}"/>`;
    let svg = '<svg xmlns="http://www.w3.org/2000/svg" width="920" height="328" viewBox="0 0 920 328" role="img" font-family="Arial, sans-serif">';
    svg += '<title>'+name+' · '+summary+'</title>'+box(0,0,920,328,'#102e37');
    svg += label(25,35,15,'ARRAYSCOPE    /    SHARED RETURN LANE','#89dbc9','start',700);
    svg += label(893,35,15,'C++ simulation    /    '+name,'#e5eff2','end');
    svg += label(25,75,25,summary,'white','start',700);
    svg += label(25,121,15,'Clock','#b0cacf');
    svg += box(149+i*68,96,66,154,'#e5eff2');
    for (let k=0;k<11;k++) {
      svg += label(182+k*68,121,16,k+14,k===i?'#102e37':'#b0cacf','middle',700);
    }
    [a,b].forEach((job,r) => {
      const y=131+r*60;
      svg += label(25,y+21,17,r?'Injected fault':'Reference','white','start',700);
      svg += label(25,y+42,14,job.dot+'  /  '+job.cycles+' clocks','#b0cacf');
      job.rows.forEach((row,k) => {
        const x=152+k*68, value=offer(row);
        const fill = {RST:'#f3afb0',idle:'#324f58',P:'#74e0c6',S:'#ffc37b'}[value.length===2?value[0]:value];
        const ink = value==='idle'?'white':'#102e37';
        svg += box(x,y,60,50,fill);
        svg += label(x+30,y+21,17,value,ink,'middle',700);
        svg += label(x+30,y+40,13,row[3]<0?'—':row[4]?'take':'hold',ink,'middle');
      });
    });
    svg += label(25,280,15,'P = panel     S = spill     RST = reset     Numbers identify replies within each source.','#b0cacf');
    svg += label(25,306,15,'Hold keeps a reply on the lane. Take transfers it. Reset cancels the selection and restarts priority.','white');
    get('resetPlot').innerHTML = svg+'</svg>';
    const describe = r => r[3]<0 ? (r[0]==='X'?'resets':'is idle') :
      (r[4]?'takes ':'holds ')+offer(r);
    get('releaseDetail').textContent = 'Clock '+(14+i)+' · Reference '+describe(a.rows[i])+
      '. Injected model '+describe(b.rows[i])+'. '+summary+'.';
  }
  reset.onchange = cursor.oninput = draw;
  draw();
})();
