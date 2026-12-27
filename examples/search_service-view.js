'use strict';
(() => {
  const get = id => document.getElementById('ss'+id);
  const [ids,keep,req,ret] = ['Ids','Keep','Req','Ret'].map(get);
  const worst = r => Math.max(...r.phases.map(v=>v.worst));
  const group = () => serviceSearch.filter(r=>r.ids===+ids.value && r.mode===keep.value);
  const text = (x,y,value,color='#def1f2',size=16,anchor='middle') =>
    '<text x="'+x+'" y="'+y+'" fill="'+color+'" font-size="'+size+'" text-anchor="'+anchor+'">'+value+'</text>';
  function draw() {
    const designs = group();
    const rows = designs.filter(r=>r.request===req.value);
    const selected = rows.find(r=>r.response===ret.value);
    const time = worst(selected);
    const phase = selected.phases.findIndex(v=>v.worst===time);
    const edges = selected.phases[phase].pair;
    const misses = selected.phases.reduce((n,v)=>n+v.misses,0);
    const rotated = designs.filter(r=>r.response!=='0101' && r.response!=='1010');
    const best = Math.min(...designs.map(worst));
    get('Result').textContent = 'Selected schedule — '+time+' clocks in the worst case. '+
      misses+' late pairs across five phases. Best with adjacent openings — '+
      Math.min(...rotated.map(worst))+' clocks. Best overall — '+best+' clocks.';
    get('Command').textContent = ['python3 -B examples/service_search.py --replay',
      ids.value,keep.value,req.value,ret.value,phase,...edges].join(' ');
    get('Rows').innerHTML = selected.phases.map((v,i)=>
      '<tr><th scope="row">'+i+'</th>'+[v.single,v.worst,v.misses,v.pairs,v.pair.join(', ')]
        .map(n=>'<td>'+n+'</td>').join('')+'</tr>').join('');
    const x = i=>194+100*i, y = j=>123+51*j+(j>=4?14:0);
    const mint='#83ddce', orange='#ffbd87', muted='#b9d5dc';
    let svg='<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 884 476" role="img" aria-labelledby="ssTitle">'+
      '<title id="ssTitle">Worst finish by return mask and sink phase. Selected '+ret.value+' reaches '+time+' clocks.</title>'+
      '<rect width="884" height="476" rx="12" fill="#102f42"/><g font-family="sans-serif">'+
      text(27,38,'Joint completion in model clocks','white',22,'start')+
      text(854,36,'Request '+req.value+'   /   '+ids.value+' IDs   /   '+keep.value,muted,16,'end')+
      text(30,83,'Return',muted,16,'start')+text(779,83,'Worst phase',muted);
    for(let i=0;i<5;i++) svg+=text(x(i),83,'Phase '+i,muted);
    rows.forEach((r,j)=>{
      svg+=text(30,y(j)+6,r.response,'white',19,'start');
      r.phases.forEach((v,i)=>{
        svg+='<rect x="'+(x(i)-45)+'" y="'+(y(j)-20)+'" width="90" height="40" rx="5" fill="'+
          (v.worst<=147?mint:orange)+'"/>'+text(x(i),y(j)+6,v.worst,'#102f42',18);
      });
      svg+=text(779,y(j)+7,worst(r),worst(r)<=147?mint:orange,21);
      if(r===selected) svg+='<rect x="16" y="'+(y(j)-24)+'" width="852" height="48" rx="8" stroke="white" stroke-width="2" fill="none"/>';
    });
    get('Plot').innerHTML=svg+text(27,450,'Two return slots per four clocks',muted,16,'start')+
      text(854,450,'Green ≤ 147     /     Orange > 147',muted,16,'end')+'</g></svg>';
  }
  for(const el of [ids,keep,req,ret]) el.onchange=draw;
  get('Best').onclick=()=>{
    const choice = group().reduce((a,b)=>worst(a)<=worst(b)?a:b);
    req.value=choice.request;
    ret.value=choice.response;
    draw();
  };
  draw();
})();
