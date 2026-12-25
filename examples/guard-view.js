'use strict';
(() => {
  const get = id => document.getElementById(id);
  const a = get('delayA'), b = get('delayB'), m = get('guardMask');
  const names = ['Two tags · eager','Tuned timeout','With fallback','One tag'];
  const colors = ['#506784','#b04c2b','#087668','#675194'];
  function options(field, values) {
    field.innerHTML = '<option value="">All</option>' +
      [...new Set(values)].map(v=>`<option value="${v}">${v}</option>`).join('');
    field.value = '';
    field.onchange = render;
  }
  // Each configuration contains summaries over 20 reset pairs, in order.
  // The guard swaps the whole configuration, never an individual outcome.
  function metrics(r,k) {
    return [r[7],r[8],r[4]===1?r[7]:r[8],r[9]][k];
  }
  function render() {
    const rows = guardRows.filter(r=>(!a.value || +a.value===r[0]) &&
      (!b.value || +b.value===r[1]) && (!m.value || m.value===r[2]));
    const n = rows.length*20, rejected = rows.filter(r=>r[3]!==r[4]).length;
    const summary = names.map((name,k)=>{
      const data = rows.map(r=>metrics(r,k));
      const sum = i=>data.reduce((s,r)=>s+r[i],0), peak = i=>Math.max(...data.map(r=>r[i]));
      return [sum(1), (sum(0)/n).toFixed(2), peak(4), peak(6), sum(7), sum(3)];
    });
    const max = Math.max(1,...summary.map(r=>r[0]));
    const label = (x,y,t,size=15,color='#153248',weight=500,anchor='start') =>
      `<text x="${x}" y="${y}" font-size="${size}" font-weight="${weight}" fill="${color}" text-anchor="${anchor}">${t}</text>`;
    const rect = (x,y,w,h,c)=>`<rect x="${x}" y="${y}" width="${w}" height="${h}" rx="4" fill="${c}"/>`;
    const columns = [449,548,627,712,804,909];
    let svg = '<svg xmlns="http://www.w3.org/2000/svg" width="960" height="412" viewBox="0 0 960 412" role="img" aria-label="Stale replies and paired recovery penalties by issue policy" font-family="DejaVu Sans,sans-serif">';
    svg += rect(0,0,960,412,'white')+label(18,35,'What does waiting cost?',24,'#153248',700)
      +label(941,34,'ARRAYSCOPE   /   SYNTHETIC RESETS',13,'#4b6277',700,'end')
      +label(18,65,`${n} reset scenarios    •    A ${a.value||'all'}    /    B ${b.value||'all'}    /    mask ${m.value||'all'}    •    Fallback on ${rejected} of ${rows.length} configurations`)
      +label(18,107,'Issue policy',14,'#465972',700)+label(200,107,'Stale replies',14,'#465972',700);
    ['Total','Mean','Peak','Max Δ','Δ > 3','Idle'].forEach((s,i)=>{
      svg += label(columns[i],107,s,14,'#465972',700,'middle');
    });
    summary.forEach((r,i)=>{
      const y=145+i*53;
      if(i===2) svg += rect(6,y-29,948,46,'#e2f4ee');
      svg += label(18,y,names[i],16,colors[i],700)+rect(200,y-16,199,20,'#edf1f5')
        +rect(200,y-16,199*r[0]/max,20,colors[i]);
      r.forEach((v,j)=>{svg+=label(columns[j],y,v,16,j===4&&v?'#a23217':'#153248',i===2?700:500,'middle');});
    });
    svg += label(18,342,'Mean and peak are recovery clocks. Δ compares the same input against two eager tags.',15)
      +label(18,368,'Δ > 3 counts inputs over the limit. Idle counts open setup clocks with no eligible transfer.',15)
      +label(18,394,'The guard tests every reset pair for each delay pair and mask before selecting one policy.',14,'#476377')+'</svg>';
    get('guardPlot').innerHTML=svg;
    get('guardStatus').textContent = rows.length===1 ?
      `Candidate H = ${rows[0][3]}. ${rejected?'Rejected. Use eager issue.':rows[0][4]===1?'Keep eager issue.':'Keep this timeout.'}` :
      `Fallback prevents ${summary[1][4]} limit violations in this selection. Guarded stale replies: ${summary[2][0]}.`;
    for (const high of [false,true]) {
      const col = high?6:5;
      const r = rows.reduce((best,row)=>(high?row[8][col]>best[8][col]:row[8][col]<best[8][col])?row:best);
      const j = r[col], x = 1+Math.floor(j/5);
      get(high?'slowCase':'fastCase').textContent =
        `python3 -B examples/issue_guard.py --case ${r[0]} ${r[1]} ${r[2]} ${x} ${x+1+j%5}`;
    }
  }
  [a,b,m].forEach((el,i)=>options(el,guardRows.map(r=>r[i])));
  get('clearGuard').onclick=()=>{a.value=b.value=m.value='';render();};
  get('showLoss').onclick=()=>{a.value='8';b.value='4';m.value='00111';render();};
  render();
})();
