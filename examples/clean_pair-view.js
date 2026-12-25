(() => {
  'use strict';
  const get = id => document.getElementById(id);
  const pick = get('reuseCase'), step = get('reuseStep');
  const policies = ['retain', 'first', 'unused'];
  const shade = {K:'#80e1ca',Y:'#afceff',R:'#ffc887'};
  const label = (x,y,value,size=15,color='#e5eff2',align='start',weight=400) =>
    `<text x="${x}" y="${y}" font-size="${size}" fill="${color}" text-anchor="${align}" font-weight="${weight}">${value}</text>`;
  const box = (x,y,w,h,color) =>
    `<rect x="${x}" y="${y}" width="${w}" height="${h}" rx="6" fill="${color}"/>`;
  pick.innerHTML = reuseGrid.map(({mask,lane,delay},i)=>
    `<option value="${i}">${mask} · ${lane} · delay ${delay}</option>`).join('');
  pick.value = 8;
  function describe(run,k) {
    const [t,pos,w,source,why,when] = run.uses[k];
    const event = run.changes.find(([clock,id,reason])=>clock===when && id===w && reason===why);
    const prefix = 'W'+w+' ';
    if (source==='Y') return prefix+'issued at '+when+', forwarded at '+t;
    if (source==='K') return prefix+'saved at '+when+', reused at '+t;
    if (why==='replaced') return prefix+'replaced by W'+event[3]+' at '+when+', reload at '+t;
    if (why==='bypassed') return prefix+'skipped to keep W'+event[3]+' at '+when+', reload at '+t;
    return prefix+why+' at '+when+', reload at '+t;
  }
  function draw() {
    const {mask,lane,delay,runs} = reuseGrid[pick.value];
    const k=Number(step.value)-1;
    const diff=runs[0].clocks-runs[2].clocks;
    const headline=diff===0?'Same runtime as retain':'unused takes '+Math.abs(diff)+
      (Math.abs(diff)===1?' clock':' clocks')+(diff>0?' fewer':' more')+' than retain';
    let svg='<svg xmlns="http://www.w3.org/2000/svg" width="920" height="480" viewBox="0 0 920 480" role="img" font-family="Arial, sans-serif">';
    svg+='<title>Simulated partial-sum reuse. '+headline+'.</title>'+box(0,0,920,480,'#102e37');
    svg+=label(24,32,'ARRAYSCOPE    /    PARTIAL SUMS',15,'#80e1ca','start',700);
    svg+=label(894,32,'C++ model    /    140 bytes    /    '+mask+'    /    '+lane+'    /    Delay '+delay,15,'white','end');
    svg+=label(24,73,headline,26,'white','start',700);
    svg+=label(24,112,'Policy')+label(171,112,'Clocks',15,'white','middle')+label(253,112,'Reload',15,'white','middle');
    svg+=box(305+99*k,90,96,214,'#46616b');
    for(let n=0;n<6;n++) svg+=label(353+n*99,112,'Use '+(n+1),15,'white','middle');
    runs.forEach((r,i)=>{
      const y=122+61*i;
      svg+=label(24,y+31,policies[i],18,'white','start',700);
      svg+=label(171,y+31,r.clocks,19,'white','middle',700)+label(253,y+31,r.reads+' B',17,'white','middle');
      r.uses.forEach(([t,pos,w,src],n)=>{
        const x=353+n*99;
        svg+=box(x-43,y,86,53,shade[src])+label(x,y+22,src+' · W'+w,16,'#102e37','middle',700);
        svg+=label(x,y+42,'clock '+t,14,'#102e37','middle');
      });
    });
    svg+=label(24,330,'K = retained pair      Y = pending write      R = reload      W = transaction ID within each run',15,'#cce2e5');
    svg+=label(24,364,'Use '+(k+1)+'    /    Output words '+runs[0].uses[k][1]+' and '+(runs[0].uses[k][1]+1),17,'white','start',700);
    runs.forEach((r,i)=>{
      svg+=label(24,396+i*28,policies[i],16,'#80e1ca','start',700)+label(150,396+i*28,describe(r,k),16);
    });
    get('reusePlot').innerHTML=svg+'</svg>';
    get('reuseInfo').textContent=headline+'. Use '+(k+1)+'. '+runs.map((r,i)=>policies[i]+' — '+describe(r,k)+'.').join(' ');
  }
  pick.onchange=step.oninput=draw;
  for (const [id,i,k] of [['reuseEdge',8,3],['reuseWin',16,2],['reuseLoss',17,6]]) {
    get(id).onclick=()=>{pick.value=i;step.value=k;draw();};
  }
  draw();
})();
