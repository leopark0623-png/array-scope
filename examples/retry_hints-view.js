'use strict';
(() => {
  const el = id => document.getElementById(id);
  const profiles = {
    short: ['Short peer burst','Round-robin, 2 peer reads, one reply slot every 8 clocks.'],
    busy: ['Busy peer','Round-robin, 16 peer reads, one reply slot every 8 clocks.'],
    queued: ['Sparse requests','Round-robin, 2 peer reads, one request and reply slot every 5 clocks.'],
    fixed: ['Fixed turns','Alternating ownership, 2 peer reads, one reply slot every 5 clocks. An unused peer turn stays idle.']
  };
  const modes = ['Sink only','Peer replies done','Direct issue','Both observations'];
  function plot() {
    const name = el('profile').value;
    const {count,stats} = retryHints[name];
    el('setup').textContent = profiles[name][1]+' Direct issue needs a spare tag and an empty request queue.';
    const label = (x,y,t,size=15,color='#173448',align='start') =>
      `<text x="${x}" y="${y}" font-size="${size}" fill="${color}" text-anchor="${align}">${t}</text>`;
    let svg = `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 840 306" width="840" height="306" role="img" aria-label="Mean silence detection delay and maximum delay in clocks" font-family="DejaVu Sans, sans-serif" font-weight="600">
      <rect width="840" height="306" rx="12" fill="#f3f7fa"/>`;
    svg+=label(24,33,'ARRAYSCOPE    /    '+profiles[name][0].toUpperCase()+'    •    '+count+' SIMULATIONS',14,'#00675d');
    svg+=label(24,72,'Clocks from final reset to timeout',23);
    svg+=label(676,72,'Mean',15,'#496477','end')+label(805,72,'Maximum',15,'#496477','end');
    stats.forEach(({total,worst},i)=>{
      const y=99+47*i, color=['#4c667b','#276c9a','#276c9a','#007467'][i];
      svg+=label(24,y+18,modes[i]);
      svg+=`<rect x="200" y="${y}" width="398" height="24" rx="4" fill="#dbe6ec"/>
        <rect x="200" y="${y}" width="${(total/count*6).toFixed(2)}" height="24" rx="4" fill="${color}"/>`;
      svg+=label(676,y+18,(total/count).toFixed(2),17,color,'end')+label(805,y+18,worst,17,color,'end');
    });
    el('bars').innerHTML=svg+'</svg>';
    el('saving').textContent='Both flags cut mean detection delay by '+(100*(1-stats[3].total/stats[0].total)).toFixed(1)+
      '%. Alerts arrived earlier in '+stats[3].faster+' of '+count+' runs. In '+stats[3].tight+' runs the deadline was exactly the first legal offer observed on the clean trace.';
  }

  let mask=3;
  function replay() {
    const width=Number(el('width').value);
    mask &= (1<<width)-1;
    const {rows,clean}=retryHints.replay;
    const r=rows[width][mask], word=r.symbols[1];
    const fmt=n=>n.toString(2).padStart(width,'0');
    el('bits').innerHTML=Array.from(fmt(word),(b,i)=>{
      const pos=width-i-1;
      return `<button data-index="${pos}" aria-label="Bit ${pos}, value ${b}" aria-pressed="${Boolean(mask & (1<<pos))}">${b}</button>`;
    }).join('');
    el('symbol').textContent='Sent '+fmt(word^mask)+'  →  Read '+fmt(word)+'  ·  XOR '+fmt(mask);
    const fail=r.status==='timeout';
    el('verdict').dataset.fail=String(fail);
    el('verdict').textContent=(fail?'False timeout at '+r.alarm:'Accepted as on time')+
      ' · Offer '+clean.offer+' · Inclusive deadline '+r.deadline;
    el('why').textContent=r.fallbacks?'Invalid code. The watchdog falls back to the sink-only deadline.':
      'Decoded flags · Direct issue '+(r.flags&2?'yes':'no')+' · Peer replies done '+(r.flags&1?'yes':'no')+
      '. '+(mask?'The altered symbol is another valid code.':'The original observation is intact.');
    el('command').textContent='python3 -B examples/retry_hints.py --profile short --resets 11 12 --width '+width+' --xor '+mask;
  }
  el('bits').onclick=event=>{
    const bit=event.target.dataset.index;
    if (bit===undefined) return;
    mask ^= 1<<Number(bit);
    replay();
    el('bits').querySelector('[data-index="'+bit+'"]').focus();
  };
  el('two').onclick=()=>{mask=3; replay();};
  el('none').onclick=()=>{mask=0; replay();};
  el('profile').onchange=plot;
  el('width').onchange=replay;
  plot();
  replay();
})();
