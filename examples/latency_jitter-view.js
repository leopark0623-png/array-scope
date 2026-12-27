'use strict';
(() => {
  const get = k=>document.getElementById('lj'+k);
  const names=['Fixed five','One slow read','Any mix'];
  const mark = (x,y,value,size=15,color='#d3e4ed',align='start')=>
    '<text x="'+x+'" y="'+y+'" font-size="'+size+'" fill="'+color+'" text-anchor="'+align+'">'+value+'</text>';
  const rect = (x,y,w,h,color)=>
    '<rect x="'+x+'" y="'+y+'" width="'+w+'" height="'+h+'" rx="3" fill="'+color+'"/>';
  const x = i=>162+11*i;
  function draw() {
    const n=+get('Traffic').value, t=+get('Time').value;
    get('Edge').textContent=String(t);
    const actual=latencyJitter.find(r=>r.limit===n);
    const byStart=new Map(actual.rows.map(r=>[r[0],r]));
    const miss='#ffb178', ok='#6ce0ca';
    const counts=[],commands=[];
    let svg='<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 884 388" role="img" aria-labelledby="ljTitle">'+
      '<title id="ljTitle">Deadline misses by arrival for '+names[latencyJitter.indexOf(actual)]+' traffic. Selected '+t+'.</title>'+
      '<rect width="884" height="388" rx="12" fill="#102f42"/><g font-family="sans-serif">'+
      mark(23,37,'Shared memory deadlines',22,'white')+
      mark(856,36,['Fixed five clocks','Up to one slow read','All 256 delay patterns'][latencyJitter.indexOf(actual)],17,'white','end')+
      mark(23,86,'Designed for')+mark(161,86,'Burst arrival edge')+mark(815,86,'Misses',15,'#d3e4ed','middle');
    get('Rows').innerHTML=latencyJitter.map(({starts,limit},i)=>{
      const y=106+64*i;
      let count=0;
      svg+=mark(23,y+25,names[i],16,'white');
      starts.forEach((s,a)=>{
        const [,j,p]=byStart.get(s);
        const late=j[0]>147 || p[0]-a>65;
        if(late) count++;
        svg+=rect(x(a),y,9,40,late?miss:ok);
      });
      counts.push(count);
      svg+=mark(815,y+26,count+' / 55',18,count?miss:ok,'middle');
      const [s,[joint,phase,mask,...edges],p]=byStart.get(starts[t]);
      const pattern=Array.from({length:8},(_,k)=>5+((mask>>k)&1)).join(' ');
      commands.push(['python3 -B examples/latency_jitter.py --replay',limit,n,t,'joint'].join(' '));
      return '<tr><th scope="row">'+names[i]+'</th>'+[s,joint,p[0]-t,pattern,phase,edges.join(', ')||'None']
        .map(v=>'<td>'+v+'</td>').join('')+'</tr>';
    }).join('');
    for(const a of [0,5,10,15,20,25,30,35,40,45,50,54]) svg+=mark(x(a)+4,308,a,14,'#d3e4ed','middle');
    get('Plot').innerHTML=svg+'<rect x="'+(x(t)-2)+'" y="99" width="13" height="182" fill="none" stroke="white" stroke-width="2"/>'+
      rect(24,343,14,14,ok)+mark(47,356,'Both deadlines met')+rect(255,343,14,14,miss)+
      mark(278,356,'At least one miss')+mark(855,356,'Selected arrival '+t,16,'white','end')+'</g></svg>';
    get('Summary').textContent='Arrivals with a missed deadline — '+names.map((name,i)=>name+' '+counts[i]).join(' · ');
    get('Commands').textContent=commands.join('\n');
  }
  get('Time').oninput=get('Traffic').onchange=draw;
  get('Case').onclick=()=>{ get('Traffic').value='8'; get('Time').value='47'; draw(); };
  draw();
})();
