'use strict';
const el = id => document.getElementById(id);
const {hits} = sinkTrigger;
const span = h => h.first - h.reset + 1;
const covered = depth => hits.filter(h => span(h) <= depth).length;

function chart(depth) {
  const total = hits.length, n = covered(depth);
  const label = (x,y,value,size=16,color='#123449',weight=500) =>
    `<text x="${x}" y="${y}" font-size="${size}" fill="${color}" font-weight="${weight}">${value}</text>`;
  const bar = (y,title,value,fill) =>
    label(30,y+20,title,16,'#123449',600) +
    `<rect x="216" y="${y}" width="484" height="26" rx="4" fill="#e5edf1"/>
     <rect x="216" y="${y}" width="${484*value/total}" height="26" rx="4" fill="${fill}"/>` +
    label(720,y+20,value+' / '+total,17,'#123449',700);
  return `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 840 270" width="840" height="270"
    role="img" aria-label="Reset visible in ${n} rolling captures and ${total} pinned captures"
    font-family="DejaVu Sans, sans-serif">
    <rect width="840" height="270" fill="#f5f9fa" rx="12"/>
    ${label(30,35,'ArrayScope   /   SIMULATED BYTE SINK     •     '+depth+' RECORD SLOTS',14,'#00695f',700)}
    ${label(30,75,'Captures that retain the reset and first mismatch',25,'#123449',700)}
    ${bar(103,depth+' rolling',n,'#36639a')}
    ${bar(150,(depth-1)+' rolling + 1 reset',total,'#00776c')}
    ${label(30,213,'A continuous record needs up to 15 slots to span both events.',17)}
    ${label(30,241,'Pinning the reset can leave a gap. Counts exclude the predictor and control state.',15,'#425f71')}
    </svg>`;
}

function decode(v) {
  if (!v) return 'Idle';
  const byte = (v & 255).toString(16).toUpperCase().padStart(2,'0');
  return `Byte ${(v >> 8) & 3} · 0x${byte}${v & 1024 ? ' · last' : ''} · ${v & 4096 ? 'sent' : 'held'}`;
}

function render() {
  const depth = Number(el('depth').value);
  const pinned = el('pinned').checked;
  const history = depth - Number(pinned);
  const h = hits[Number(el('case').value)];
  el('count').textContent = String(depth);
  el('plot').innerHTML = chart(depth);
  const count = pinned ? hits.length : covered(depth);
  el('result').textContent = `${count} of ${hits.length} captures retain reset · ${history} rolling slots including the trigger`;
  const start = Math.max(0,h.first-history+1);
  const anchor = pinned && h.reset < start;
  const status = h.reset >= start ? 'Reset in window' : anchor ? 'Reset pinned' : 'Reset overwritten';
  const parity = h.parity < 0 ? 'Parity misses this run' : 'Parity and controls flag clock '+h.parity;
  el('story').textContent = `${status} · First mismatch at ${h.first} · ${parity}.`;
  const row = t => {
    const expected = h.expected[h.expected.length-1-h.first+t];
    const error = t === h.first, reset = t === h.reset;
    const events = [reset && 'Reset',error && 'Trigger'].filter(Boolean).join(' + ');
    return `<tr class="${error ? 'error' : reset ? 'reset' : ''}"><td>${t}</td><td>${events || '—'}</td><td>${decode(expected)}</td><td>${decode(error ? h.actual : expected)}</td></tr>`;
  };
  let html = anchor ? row(h.reset) : '';
  if (anchor && start > h.reset+1)
    html += `<tr><td colspan="4">Clocks ${h.reset+1}–${start-1} omitted</td></tr>`;
  for (let t=start; t<=h.first; ++t) html += row(t);
  el('rows').innerHTML = html;
}

function selectCase(fault,reset) {
  el('case').value = String(hits.findIndex(h => h.group==='base' && h.fault===fault && h.reset===reset));
  render();
}
el('case').innerHTML = hits.map((h,i) =>
  `<option value="${i}">${h.group} / ${h.fault} / reset ${h.reset} → ${h.first}</option>`).join('');
el('depth').oninput = el('case').onchange = el('pinned').onchange = render;
el('delay').onclick = () => selectCase('carry',12);
el('held').onclick = () => selectCase('mux',13);
el('delay').onclick();
