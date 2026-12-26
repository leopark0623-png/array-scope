'use strict';
(() => {
  const get=id=>document.getElementById(id);
  const mode=get('budgetMode'),edge=get('budgetEdge');
  const names=['Stage · 2 IDs','Ring · 2 IDs','Ring · 3 IDs','Ring · 4 IDs'];
  const group=()=>traceBudget.series[Number(mode.value)];
  mode.onchange=()=>{
    const {rows}=group();
    edge.min=String(rows[0][0]);
    edge.max=String(rows[rows.length-1][0]);
    edge.value=String([62,90,101][Number(mode.value)]);
    edge.oninput();
  };
  edge.oninput=()=>{
    const {rows,first,retry,prefix}=group();
    const [t,...jobs]=rows[Number(edge.value)-Number(edge.min)];
    const resets=[...prefix,t].join(', ');
    const limit=Number(mode.value)===2?500:300;
    const x=c=>160+560*c/limit;
    let svg='<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 920 368" role="img">'+
      '<title>Completion after reader reset edges '+resets+'</title>';
    function box(l,t,w,h,c){
      svg+='<rect x="'+l+'" y="'+t+'" width="'+w+'" height="'+h+'" fill="'+c+'"/>';
    }
    function label(l,t,s,size=15,c='#fff',anchor='start'){
      svg+='<text x="'+l+'" y="'+t+'" font-family="sans-serif" font-size="'+size+
        '" fill="'+c+'" text-anchor="'+anchor+'">'+s+'</text>';
    }
    box(0,0,920,368,'#102f42');
    label(22,34,'Reader reset edges   '+resets,21);
    label(895,34,'Read '+first+'   /   Retry '+retry+' clocks',16,'#bed8de','end');
    const colors=['#57d4c1','#ffca80','#a59bf7'];
    ['Producer cycles','Holds','Trace drain'].forEach((s,i)=>{
      const left=[22,204,312][i];
      box(left,57,14,14,colors[i]);
      label(left+22,70,s);
    });
    label(22,112,'Layout',15,'#bed8de');
    label(795,112,'Matrix',15,'#bed8de','end');
    label(894,112,'Joint',15,'#bed8de','end');
    for(let i=0;i<=5;i++){
      const v=i*limit/5;
      box(x(v),121,1,201,'#385a70');
      label(x(v),112,v,14,'#bed8de','middle');
    }
    jobs.forEach(([pub,end,holds],i)=>{
      const top=135+i*50;
      label(22,top+19,names[i],16);
      let start=0;
      [pub-holds,holds,end-pub].forEach((v,k)=>{
        box(x(start),top,x(start+v)-x(start),26,colors[k]);
        if(x(v)-x(0)>36)label((x(start)+x(start+v))/2,top+18,v,14,'#0c2738','middle');
        start+=v;
      });
      label(795,top+20,pub,18,'#fff','end');
      label(894,top+20,end,18,'#fff','end');
    });
    label(22,349,'Elapsed clocks by component   /   Joint completion includes trace drain',15,'#bed8de');
    get('budgetChart').innerHTML=svg+'</svg>';
    const delta=jobs[2][1]-jobs[1][1];
    get('budgetSummary').textContent='Reset edges '+resets+'. With three IDs the ring finishes '+
      (delta===0?'at the same time as':Math.abs(delta)+' clocks '+(delta<0?'earlier than':'later than'))+
      ' with two IDs ('+jobs[1][1]+' → '+jobs[2][1]+').';
    get('budgetRows').innerHTML=jobs.map((j,i)=>{
      const issues=j[5].map(([time,seq,id])=>time+' · R'+seq+' · ID'+id);
      return '<tr><th scope="row">'+names[i]+'</th><td>'+j[3]+'</td><td>'+
        (j[4].join(', ')||'None')+'</td><td>'+(issues.join('<br>')||'None')+'</td></tr>';
    }).join('');
  };
  mode.onchange();
})();
