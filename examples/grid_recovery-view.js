'use strict';
(() => {
  const get = id => document.getElementById('rg'+id);
  const [ids,mode,limit,first,second,map,find] =
    ['Ids','Mode','Limit','First','Second','Map','Find'].map(get);
  // In the file all pairs inside the original window precede the extension.
  const at = (a,b) => b < 92 ? a*(183-a)/2+b-a-1 : 4186+a*35+b-92;
  const rows = recoveryGrid.map(r => {
    const times = Array.from(r.times,c => 92+5*(c.charCodeAt(0)-65));
    const pairs = times.slice(93);
    return {...r, pairs, single:Math.max(...times.slice(1,93)), worst:Math.max(...pairs)};
  });
  const x = b => 56+5*b, y = a => 98+5*a;
  const label = (u,v,s,size=15,color='#deeff2',anchor='start') =>
    '<text x="'+u+'" y="'+v+'" text-anchor="'+anchor+'" fill="'+color+'" font-size="'+size+'">'+s+'</text>';
  let best;
  function draw() {
    const a = +first.value;
    second.min = String(a+1);
    const b = Math.max(a+1,+second.value);
    second.value = String(b);
    get('A').textContent = a;
    get('B').textContent = b;
    const deadline = +limit.value;
    const row = rows.find(r => r.ids===+ids.value && r.mode===mode.value);
    const t = row.pairs[at(a,b)];
    const summary = rows.map(r => {
      const early = r.pairs.slice(0,4186).filter(v=>v>deadline).length;
      const all = r.pairs.filter(v=>v>deadline).length;
      return [r.pairs[at(a,b)],r.single,r.worst,early,all];
    });
    const [,,,early,all] = summary[rows.indexOf(row)];
    get('Rows').innerHTML = rows.map((r,i) =>
      '<tr'+(r===row?' style="background:#d9f1eb"':'')+'><th scope="row">'+r.ids+' / '+r.mode+'</th>'+
      summary[i].map(v=>'<td>'+v+'</td>').join('')+'</tr>').join('');
    get('Status').textContent = 'Edges '+a+' and '+b+' finish in '+t+' clocks. '+
      (t<=deadline?'Deadline met.':'Late by '+(t-deadline)+' clocks.')+
      ' Extending the window adds '+(all-early)+' misses.';
    let base='', misses='';
    best = null;
    for (let i=0;i<92;i++) {
      base += 'M'+x(i+1)+' '+y(i)+'h'+(5*(126-i))+'v5H'+x(i+1)+'z';
      for (let j=i+1;j<=126;) {
        if (row.pairs[at(i,j)]<=deadline) { j++; continue; }
        if (!best || j<best[1]) best=[i,j];
        const start=j;
        while(j<=126 && row.pairs[at(i,j)]>deadline) j++;
        misses+='M'+x(start)+' '+y(i)+'h'+(5*(j-start))+'v5H'+x(start)+'z';
      }
    }
    find.disabled=!best;
    const mint='#83ddce', amber='#ffb670', muted='#b6ced8';
    let svg='<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 900 610" role="img" aria-labelledby="rgTitle">'+
      '<title id="rgTitle">'+early+' early misses and '+all+' total misses for '+row.ids+' IDs, '+row.mode+'</title>'+
      '<rect width="900" height="610" rx="12" fill="#102f42"/><g font-family="sans-serif">'+
      label(26,37,'Reader resets and the '+deadline+'-clock deadline',22,'white')+
      label(870,36,row.ids+' IDs  /  '+row.mode,18,mint,'end')+
      label(64,69,'Second reset edge',15,muted)+label(x(92)+8,69,'Extended window',15,amber)+
      '<path d="'+base+'" fill="#26716e"/><path d="'+misses+'" fill="'+amber+'"/>'+
      '<path d="M'+x(92)+' 93v470" stroke="white" stroke-width="1.5" stroke-dasharray="4 4"/>'+
      '<circle cx="'+(x(b)+2.5)+'" cy="'+(y(a)+2.5)+'" r="9" fill="none" stroke="white" stroke-width="2"/>';
    for(const n of [1,20,40,60,80,92,110,126]) svg+=label(x(n)+2,91,n,13,muted,'middle');
    for(const n of [0,20,40,60,80,91]) svg+=label(48,y(n)+6,n,13,muted,'end');
    svg+=label(66,537,'First reset edge',15,muted)+label(720,121,'Missed deadlines',16,amber)+
      label(720,168,early+' / 4,186',21)+label(720,191,'Through edge 91',14,muted)+
      label(720,250,all+' / 7,406',21)+label(720,273,'Through edge 126',14,muted)+
      label(720,345,'Worst pair',15,muted)+label(720,374,row.worst+' clocks',21)+
      label(720,451,'Edges '+a+' and '+b,15,muted)+label(720,482,t+' clocks',21,t>deadline?amber:mint)+
      label(28,591,'Teal = on time',15,mint)+label(205,591,'Orange = late',15,amber)+
      label(400,591,'Circle = selected pair',15)+label(870,591,'Blank = invalid order',15,muted,'end');
    map.innerHTML=svg+'</g></svg>';
  }
  function select(a,b) {
    first.value=String(a);
    second.min=String(a+1);
    second.value=String(b);
    draw();
  }
  find.onclick=()=>{ if(best) select(...best); };
  map.onclick=e=>{
    const box=map.querySelector('svg').getBoundingClientRect();
    const a=Math.floor(((e.clientY-box.top)*610/box.height-y(0))/5);
    const b=Math.floor(((e.clientX-box.left)*900/box.width-x(0))/5);
    if(a>=0 && a<92 && b>a && b<=126) select(a,b);
  };
  for (const el of [ids,mode,limit,first,second]) el.oninput=draw;
  draw();
})();
