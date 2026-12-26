'use strict';
(() => {
  const get = id => document.getElementById(id);
  const pick = get('pathCase'), slider = get('pathStep');
  const current = () => retryPath.paths[Number(pick.value)];
  const sign = n => n > 0 ? '+' + n : String(n);

  function chart(path, selected) {
    const {states, steps} = path;
    const x = i => 85 + 678*i/steps.length;
    const y = i => 168 - 9*(states[i].clocks[2] - states[0].clocks[2]);
    const edge = steps[selected-1].edge;
    const ink = '#123645', green = '#007865', rust = '#ac451c';
    const svg = [
      '<svg xmlns="http://www.w3.org/2000/svg" width="840" height="434" viewBox="0 0 840 434" role="img">',
      '<title>Effect of wait at edge ' + edge + ' on joint completion</title>',
      '<rect width="840" height="434" fill="#f2f6f7" rx="12"/>',
      '<g font-family="DejaVu Sans, sans-serif" text-anchor="middle">'
    ];
    function text(x, y, value, size=14, color=ink, weight=500) {
      svg.push('<text x="'+x+'" y="'+y+'" fill="'+color+'" font-size="'+size+
               '" font-weight="'+weight+'">'+value+'</text>');
    }
    text(420, 31, 'Joint completion relative to Eager', 21, ink, 700);
    text(420, 56, 'Reset edges  ·  ' + path.edges.join('   /   ') +
         '     •     Positive means slower     •     Units in clocks');
    for (const n of [-7, 0, 7]) {
      const row = 168 - 9*n;
      svg.push('<path d="M85 '+row+' H763" stroke="'+(n ? '#c6d7da' : '#6a8892')+'"/>');
      text(54, row+5, sign(n));
    }
    svg.push('<path d="M'+x(selected)+' 78 V253" stroke="#91a8ae" stroke-dasharray="4 3"/>');
    steps.forEach(({delta}, i) => {
      const change = delta[2], color = change > 0 ? rust : green;
      svg.push('<path d="M'+x(i)+' '+y(i)+' H'+x(i+1)+'" stroke="'+ink+'" stroke-width="3"/>');
      if (change) {
        svg.push('<path d="M'+x(i+1)+' '+y(i)+' V'+y(i+1)+'" stroke="'+color+'" stroke-width="4"/>');
        text(x(i+1), change > 0 ? y(i+1)-13 : y(i+1)+21, sign(change), 16, color, 700);
      }
    });
    [selected-1, selected].forEach((i,j) => {
      svg.push('<circle cx="'+x(i)+'" cy="'+y(i)+'" r="5" stroke="'+ink+
               '" stroke-width="2" fill="'+(j ? '#f9be60' : 'white')+'"/>');
    });
    text(85, 285, '0');
    text(763, 285, steps.length);
    text(420, 285, 'Waits applied in chronological order');
    svg.push('<rect x="20" y="305" width="800" height="111" rx="9" fill="'+ink+'"/>');
    text(420, 332, 'Wait '+selected+' of '+steps.length+'   /   Edge '+edge+
         '   /   Record '+steps[selected-1].record, 15, '#b2e9dd');
    text(420, 361, 'Eager afterward   '+states[selected-1].clocks[2]+' → '+
         states[selected].clocks[2]+' clocks    ('+sign(steps[selected-1].delta[2])+')', 19, 'white', 700);
    const full = states.at(-1).clocks[2], effect = steps[selected-1].guarded[2];
    text(420, 392, 'Spare afterward   '+(full-effect)+' → '+full+' clocks    ('+
         sign(effect)+')', 19, 'white', 700);
    return svg.join('') + '</g></svg>';
  }

  function render() {
    const path = current(), i = Number(slider.value);
    const step = path.steps[i-1], a = path.states[i-1], b = path.states[i];
    const fate = {stale:'returns after cancellation', discarded:'returns but is discarded',
                  delivered:'supplies the delivered word'}[step.fate];
    get('pathChart').innerHTML = chart(path, i);
    get('pathStatus').textContent = 'If issued at edge ' + step.edge + ', the request ' + fate +
      '. Waiting changes matrix publication by ' + sign(step.delta[0]) +
      ' and final delivery by ' + sign(step.delta[1]) + ' clocks.';
    const full = path.states.at(-1).clocks[2];
    get('pathGuarded').textContent = 'If Spare stays active afterward, issuing now takes ' +
      (full-step.guarded[2]) + ' clocks and waiting takes ' + full + ' (' +
      sign(step.guarded[2]) + '). Each comparison starts from the full Spare run. Do not add these differences.';
    get('pathRows').innerHTML = a.send.map((_, r) =>
      '<tr><th scope="row">' + r + '</th>' +
      ['append','issue','reply','send'].map(k =>
        '<td>' + a[k][r] + ' → ' + b[k][r] + '</td>').join('') + '</tr>').join('');
  }

  function nextChange() {
    const steps = current().steps;
    for (let i=0; i<steps.length; i++) {
      const j = (Number(slider.value)+i) % steps.length;
      if (steps[j].delta.some(Boolean)) {
        slider.value = String(j+1);
        break;
      }
    }
    render();
  }
  pick.onchange = () => {
    const steps = current().steps;
    slider.max = String(steps.length);
    slider.value = String(steps.findIndex(s => s.delta.some(Boolean))+1);
    render();
  };
  slider.oninput = render;
  get('pathNext').onclick = nextChange;
  render();
})();
