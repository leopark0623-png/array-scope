'use strict';
(() => {
  const get = id => document.getElementById('rd'+id);
  const controls = ['Port','Retry','Edge','Limit'].map(get);
  const depths = (rows, test) => rows.flatMap((r,i) => test(r) ? [i+1] : []);
  const list = items => items.join(', ') || 'none';
  function draw() {
    const [port, retry, edge, limit] = controls.map(c => c.value);
    const group = depthCases.find(r => r.retry === +retry && (r.service ? r.service.join(' / ') : 'Open') === port);
    const rows = group.cases[+edge+1];
    const when = +edge < 0 ? 'off' : 'edge '+edge;
    const fits = depths(rows, r => r[1] <= +limit);
    const free = rs => depths(rs, r => r[0] === 92)[0];
    const worst = rows.map((_,i) => Math.max(...group.cases.map(c => c[i][1])));
    const always = depths(worst, t => t <= +limit);
    get('At').textContent = when;
    get('By').textContent = limit+' clocks';
    get('Verdict').textContent = 'Depths meeting the deadline (words) — '+list(fits)+
      '. Minimum for zero holds — '+free(rows)+'.';
    get('Risk').textContent = 'Allow any one reset on edges 0–91 or no reset. Depths that still meet the deadline — '+
      list(always)+'. Minimum for zero holds across these cases — '+Math.max(...group.cases.map(free))+
      ' words. The best worst-case finish is '+Math.min(...worst)+' clocks.';
    get('Rows').innerHTML = rows.map(([pub, joint, first, stale, retries],i) =>
      '<tr><th scope="row">'+(i+1)+'</th>'+
      [pub-92,first,stale,retries,pub,joint,joint <= +limit ? 'Yes' : 'No']
        .map(v=>'<td>'+v+'</td>').join('')+'</tr>').join('');

    const muted = '#b5cfda', ink = '#ffffff', good = '#78e4c6', late = '#ffb97f';
    const label = (x,y,s,color=ink,size=15,anchor='start') =>
      '<text x="'+x+'" y="'+y+'" text-anchor="'+anchor+'" fill="'+color+'" font-size="'+size+'">'+s+'</text>';
    const x = t => 110+6*(t-90);
    let svg = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 884 432" role="img" aria-labelledby="rdTitle">'+
      '<title id="rdTitle">Joint finish by ring depth. Deadline '+limit+' clocks. Feasible depths '+list(fits)+'.</title>'+
      '<rect width="884" height="432" rx="12" fill="#102f42"/><g font-family="sans-serif">'+
      label(25,36,'Joint finish by ring depth',ink,22)+
      label(856,35,'Port '+port+'   /   retry '+retry+'   /   reset '+when,muted,15,'end')+
      label(25,82,'Words',muted)+label(856,82,'Clocks',muted,15,'end');
    for(let t=90;t<=190;t+=20) {
      svg += label(x(t),82,t,muted,14,'middle')+
        '<path d="M'+x(t)+' 94v284" stroke="#365566"/>';
    }
    svg += '<path d="M'+x(+limit)+' 94v284" stroke="#ffffff" stroke-width="2" stroke-dasharray="4 4"/>';
    rows.forEach(([pub,joint],i) => {
      const y=111+i*36;
      const ok=joint <= +limit, color=ok ? good : late;
      svg += label(50,y+6,i+1,ink,17,'middle')+
        '<rect x="110" y="'+(y-5)+'" width="'+(x(joint)-110)+'" height="10" rx="4" fill="'+color+'"/>'+
        '<circle cx="'+x(pub)+'" cy="'+y+'" r="5" fill="#102f42" stroke="white" stroke-width="2"/>'+
        label(800,y+5,ok?'Met':'Miss',color,14,'end')+label(856,y+6,joint,color,18,'end');
    });
    get('Plot').innerHTML = svg + label(25,410,'Circle = matrix finish     /     Bar ends at joint finish',muted)+
      label(856,410,'Dashed line = '+limit+' clocks',ink,15,'end')+'</g></svg>';
  }
  controls.forEach(c => { c.oninput = draw; });
  draw();
})();
