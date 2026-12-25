(() => {
  'use strict';
  const el = id => document.getElementById('pair' + id);
  const labels = ['20 B   /   2 slots', '28 B   /   3 slots', '28 B   /   2 slots + pair'];
  const colors = ['#3d607f', '#86411b', '#006d63'];
  function render() {
    const [mask, reset, pos, d] = ['Mask','Reset','Pos','D'].map(name => el(name).value);
    const read = reset === '31';
    const rows = pairSamples[[mask,reset,pos,d].join('-')];
    const delta = rows[1][1][0] - rows[2][1][0];
    const summary = 'At 28 B with alternating banks, keeping the pair ' +
      (delta === 0 ? 'ties the third slot.' :
       (delta > 0 ? 'saves ' : 'costs ') + Math.abs(delta) + ' clocks versus a third slot.');
    const text = (x,y,s,size=14,weight=400) =>
      `<text x="${x}" y="${y}" font-size="${size}" font-weight="${weight}">${s}</text>`;
    let svg = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 920 360" role="img" aria-labelledby="pairTitle">' +
      '<title id="pairTitle">' + summary + '</title><rect width="920" height="360" fill="#f4f7fa"/>' +
      '<g font-family="DejaVu Sans,sans-serif" fill="#163049">' +
      text(20,31,'Partial sums or a deeper queue?',21,700) +
      text(20,56,`Synthetic replay   /   resets 12, ${reset}   /   mask ${mask}   /   ${read ? "read" : "write"} offset ${pos} in job 1   /   delay ${d}`) +
      text(20,89,'Scratch',13,700) + text(220,89,'Banks',13,700) + text(340,89,'Publication clock',13,700);
    ['Requests','Peak','Full','Conflict'].forEach((s,i) => { svg += text(620+i*75,89,s,13,700); });
    const scale = 210 / Math.max(...rows.flat().map(row => row[0]));
    rows.forEach((pair,i) => {
      const top = 99 + 75*i;
      svg += `<rect x="10" y="${top}" width="900" height="69" rx="6" fill="white"/>`;
      svg += text(20,top+40,labels[i],15,700);
      pair.forEach(([clock,...counts],j) => {
        const y = top+24+j*30;
        svg += text(220,y,j ? 'Alternating' : 'Single');
        svg += `<rect x="340" y="${y-12}" width="${clock*scale}" height="14" rx="3" fill="${colors[i]}"/>`;
        svg += text(350+clock*scale,y,clock,14,700);
        counts.forEach((n,k) => { svg += text(628+k*75,y,n); });
      });
    });
    el('Plot').innerHTML = svg + text(20,345,summary,14,700) + '</g></svg>';
    el('Label').textContent = 'Delay in clocks · ' + d;
    el('Summary').textContent = summary;
    el('Cmd').textContent = `python3 examples/pair_replay.py --mask ${mask} --second ${reset} --middle ${pos} --delay ${d} --keep${read ? " --read" : ""}`;
  }
  for (const name of ['Mask','Reset','Pos']) el(name).onchange = render;
  el('D').oninput = render;
  render();
})();
