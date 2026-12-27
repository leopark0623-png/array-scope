'use strict';
(() => {
  const get = id => document.getElementById(id);
  const controls = ['sizeBits','sizeStage','sizeReturn','sizePhase'].map(get);
  function draw() {
    const [bits,stage,ret,p] = controls.map(c => c.value);
    const rows = ringSizing.filter(r => r.bits === Number(bits) &&
      r.stage === Number(stage) && r.response === ret);
    const worst = rows.map(r => Math.max(...r.phases.map(v => v.words)));
    const best = Math.min(...worst);
    const winners = rows.filter((r,i) => worst[i] === best).map(r => r.request);
    const x = j => 164 + j*104;
    const y = i => 100 + i*57;
    const text = (a,b,msg,color='#e3f0f2',size=16,anchor='middle') =>
      `<text x="${a}" y="${b}" text-anchor="${anchor}" fill="${color}" font-size="${size}">${msg}</text>`;
    let svg = `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 884 330" role="img" aria-labelledby="sizeTitle">
<title id="sizeTitle">Minimum ring words by request mask and sink phase. Best worst case ${best}.</title>
<rect width="884" height="330" rx="12" fill="#102f42"/><g font-family="sans-serif">`;
    svg += text(28,36,'Ring words for zero producer stalls','#ffffff',21,'start');
    svg += text(856,35,`${bits} bits  /  ${stage} staged  /  return ${ret}`,'#bcdadf',15,'end');
    svg += text(28,82,'Request','#bcdadf',16,'start') + text(780,82,'Worst phase','#bcdadf');
    for(let j=0;j<5;j++) svg += text(x(j)+48,82,'Phase '+j,j===Number(p)?'#ffcf86':'#bcdadf');
    rows.forEach((r,i) => {
      svg += text(28,y(i)+32,r.request,'#ffffff',20,'start');
      r.phases.forEach((v,j) => {
        const color = v.words <= best ? '#83ddce' : '#ffcf86';
        svg += `<rect x="${x(j)}" y="${y(i)}" width="96" height="48" rx="5" fill="${color}"/>`;
        svg += text(x(j)+48,y(i)+31,v.words,'#102f42',21);
      });
      svg += text(780,y(i)+32,worst[i],worst[i]===best?'#83ddce':'#ffcf86',22);
    });
    svg += `<rect x="${x(Number(p))-3}" y="95" width="102" height="172" rx="8" stroke="#ffffff" stroke-width="2" fill="none"/>`;
    svg += text(28,304,'Best fixed request mask(s) across all five phases', '#bcdadf',16,'start');
    svg += text(856,304,winners.join('  /  '),'#83ddce',19,'end');
    get('sizeChart').innerHTML = svg+'</g></svg>';
    get('sizeChoice').textContent = 'For any sink phase, use '+best+' ring words with request '+
      winners.join(' or ')+'. Total trace payload including staging is '+4*(best+Number(stage))+' bytes.';
    get('sizeRows').innerHTML = rows.map(r => {
      const v = r.phases[Number(p)];
      return '<tr><th scope="row">'+r.request+'</th>'+
        [v.words,v.finish,v.words-1,v.lost,v.smallerFinish].map(n => '<td>'+n+'</td>').join('')+'</tr>';
    }).join('');
  }
  controls.forEach(c => { c.onchange = draw; });
  draw();
})();
