'use strict';
(() => {
  const get = key => document.getElementById('link'+key);
  const controls = ['Words', 'First', 'Period', 'Time'].map(get);
  const {edges, widths, studies} = traceLink;

  function chart({rows, words, first, period}, index) {
    const ink = '#15394a', slow = '#ae4e26', fast = '#00776c';
    const delta = rows.map(r => r[2][0]-r[0][0]);
    const low = Math.floor(Math.min(...delta, -1)/10)*10;
    const high = Math.ceil(Math.max(...delta, 1)/10)*10;
    const x = i => 72+(i-1)*7.25;
    const y = d => 95+176*(high-d)/(high-low);
    const out = ['<svg xmlns="http://www.w3.org/2000/svg" width="840" height="392" viewBox="0 0 840 392" role="img">',
      '<title>Joint clock difference across 101 reset edges</title>',
      '<rect width="840" height="392" fill="#f1f6f7" rx="14"/>',
      '<g font-family="DejaVu Sans, sans-serif">'];
    function label(px, py, msg, size=14, color=ink, weight=500, anchor='start') {
      out.push('<text x="'+px+'" y="'+py+'" font-size="'+size+'" font-weight="'+weight+
        '" text-anchor="'+anchor+'" fill="'+color+'">'+msg+'</text>');
    }
    label(26, 33, 'Extra clocks to finish both jobs and trace at 8 bits vs 32 bits', 21, ink, 700);
    label(26, 60, 'Ring capacity '+words+' × 32 bits   /   Read latency '+first+
          ' clocks   /   Ready once per '+period+(period===1?' clock':' clocks'));
    for (const tick of [high,0,low]) {
      label(55, y(tick)+5, tick, 14, ink, 500, 'end');
      out.push('<path d="M65 '+y(tick)+'h742" stroke="'+(tick?'#c4d2d5':ink)+'"/>');
    }
    for (let i=1;i<edges.length;i++) {
      const d = delta[i];
      out.push('<rect x="'+(x(i)-2.85)+'" y="'+y(Math.max(0,d))+'" width="5.7" height="'+
        Math.abs(y(d)-y(0))+'" fill="'+(d<0?fast:slow)+'"/>');
      if ((i-1)%10===0) label(x(i), 294, edges[i], 13, ink, 500, 'middle');
    }
    if (index) {
      out.push('<path d="M'+x(index)+' 84v193" stroke="'+ink+'" stroke-dasharray="3 3"/>',
        '<circle cx="'+x(index)+'" cy="'+y(delta[index])+'" r="5" fill="'+ink+'" stroke="white"/>');
    }
    label(432, 320, 'Reader reset edge', 14, ink, 600, 'middle');
    const d = delta[index];
    label(26, 356, (index?'Edge '+edges[index]:'No reset')+'   /   8 bits '+
      (d===0?'ties 32 bits': 'finishes '+Math.abs(d)+' clock'+(Math.abs(d)===1?'':'s')+
       (d<0?' sooner':' later')), 19, d<0?fast:d>0?slow:ink, 700);
    label(26, 379, 'Positive bars show delay. Negative bars show time saved. Zero means a tie.');
    return out.join('')+'</g></svg>';
  }

  function render() {
    const [words,first,period,i] = controls.map(c=>Number(c.value));
    const study = studies.find(s=>s.words===words && s.first===first && s.period===period);
    const row = study.rows[i], edge = edges[i];
    get('Edge').textContent = i?'at edge '+edge:'off';
    get('Time').setAttribute('aria-valuetext', get('Edge').textContent);
    get('Chart').innerHTML = chart(study,i);
    get('Rows').innerHTML = row.map((r,k)=>'<tr><th scope="row">'+widths[k]+
      ' bits</th><td>'+r.join('</td><td>')+'</td></tr>').join('');
    get('Note').textContent = study===studies[0] && edge===87 ?
      'At 32 bits the read at 86 is cancelled. At 8 bits one producer stall delays the last append to 87. Both issue at 88, but only the wider link pays retry latency.' :
      row[2][3] ? 'At 8 bits the sink discards '+row[2][3]+' of 4 bytes and restarts that word from byte zero.' :
      'The 8-bit sink accepts all 16 useful bytes without discarding a partial word.';
    get('Command').textContent = 'python3 -B examples/trace_link.py --case '+
      [words,first,period,edge??-1].join(' ');
  }
  function preset(period,edge) {
    [1,12,period,edges.indexOf(edge)].forEach((v,k)=>{controls[k].value=String(v);});
    render();
  }
  controls.forEach(c=>{c.oninput=render;});
  get('Win').onclick=()=>preset(1,87);
  get('Partial').onclick=()=>preset(8,55);
  render();
})();
