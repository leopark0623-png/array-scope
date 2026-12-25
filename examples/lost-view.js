'use strict';
(() => {
  const el = id => document.getElementById(id);
  function draw() {
    const lost = Number(el('lost').value);
    const svg = ['<svg xmlns="http://www.w3.org/2000/svg" width="900" height="308" viewBox="0 0 900 308" role="img" aria-labelledby="chartTitle">'];
    const label = lost ? 'Job '+lost+' missing' : 'Complete capture';
    svg.push('<title id="chartTitle">'+label+' · localization of 1,457 single faults</title>');
    const rect = (x,y,w,h,c) => svg.push('<rect x="'+x+'" y="'+y+'" width="'+w+'" height="'+h+'" fill="'+c+'"/>');
    function text(x,y,s,size=16,c='#ffffff',anchor='start') {
      svg.push('<text x="'+x+'" y="'+y+'" font-family="Arial,sans-serif" font-weight="600" font-size="'+size+'" fill="'+c+'" text-anchor="'+anchor+'">'+s+'</text>');
    }
    const colors = ['#76e1c9','#f6c36c','#ff8989'];
    rect(0,0,900,308,'#102f39');
    text(25,40,label,22);
    text(875,40,'1,457 modeled faults per scan',16,'#c5d8dd','end');
    const notes = [], cards = [];
    [lossData.six,lossData.seven].forEach(({rows,counts},i) => {
      const skip = lost > rows.length ? 0 : lost;
      const name = i ? 'Seven jobs' : 'Six jobs';
      const y = 82+i*112;
      const totals = counts[skip];
      text(25,y,name+' / '+(i?61:54)+' clocks',18);
      let x = 25;
      totals.forEach((n,k) => {
        const w = 850*n/1457;
        if (n) rect(x,y+14,w,23,colors[k]);
        x += w;
        text(25+k*287,y+62,['Unique','Ambiguous','Hidden'][k]+'  '+n,17,colors[k]);
      });
      notes.push(name+' ('+(skip?'lost '+skip:'complete')+'): '+totals[0]+' unique, '+totals[1]+' ambiguous, '+totals[2]+' hidden.');
      const bits = (f,b) => rows.map((r,j) => j+1===skip?'-':(r[f]>>b)&1).join('');
      const seen = bits(0,1), other = bits(3,7);
      const sources = [];
      [5,13,5,8].forEach((w,f) => {
        for(let b=0;b<w;b++) if ((f||b) && bits(f,b)===seen) sources.push('MKND'[f]+b);
      });
      cards.push('<article><h3>'+name+'</h3>Observed M0 <code>'+seen+'</code><br>M1 input <code>'+seen+'</code><br>D7 input <code>'+other+'</code><p>Matching sources: <strong>'+sources.join(', ')+'</strong></p></article>');
    });
    el('chart').innerHTML = svg.join('')+'</svg>';
    el('summary').textContent = notes.join(' ');
    el('cards').innerHTML = cards.join('');
  }
  el('lost').onchange = draw;
  el('reset').onclick = () => { el('lost').value='5'; draw(); };
  draw();
})();
