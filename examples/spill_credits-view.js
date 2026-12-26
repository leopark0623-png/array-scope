'use strict';
(() => {
  const get=id=>document.getElementById(id);
  const controls=['creditCase','creditDepth','creditMode'].map(get);
  function render(){
    const [which,index,mode]=controls.map(node=>node.selectedIndex);
    const data=spillCredits[mode],depth=index+1;
    const [base,peak,rows]=data[['witness','held','original'][which]];
    const chosen=rows.slice(index*3,index*3+3);
    const delta=chosen[1][0]-chosen[0][0];
    const times=chosen.map(row=>row[0]).concat(base);
    const names=['Strict','Recycle','Resize','Reference (4)'];
    const colors=['#96c5f6','#63e0ca','#ffce88','#bdcfd7'];
    let svg='<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 920 368" role="img"><title>Elapsed clocks to matrix publication</title>';
    function label(x,y,value,size=16,color='#f6fbfc',align='start'){
      svg+='<text x="'+x+'" y="'+y+'" fill="'+color+'" font-family="sans-serif" font-size="'+size+'" text-anchor="'+align+'">'+value+'</text>';
    }
    svg+='<rect width="920" height="368" fill="#102f42"/>';
    label(26,38,'Clock count to matrix publication',22);
    label(894,38,(mode?'Logical operation':'Request ID')+'   /   '+depth+' reply slot'+(depth>1?'s':''),17,'#bcdae6','end');
    label(26,82,'Admission',15,'#bcdae6');
    label(165,82,'Elapsed clocks   ·   shorter is earlier',15,'#bcdae6');
    label(763,82,'Requests',15,'#bcdae6','end');
    label(891,82,'Peak waiting',15,'#bcdae6','end');
    times.forEach((t,i)=>{
      const y=101+52*i,width=455*t/Math.max(...times);
      label(26,y+21,names[i]);
      svg+='<rect x="165" y="'+y+'" width="'+width+'" height="29" rx="4" fill="'+colors[i]+'"/>';
      label(176+width,y+21,t,17,colors[i]);
      label(763,y+21,i===3?'—':chosen[i][2],16,'#fff','end');
      label(891,y+21,i===3?peak:chosen[i][1],16,'#fff','end');
    });
    const result=delta===0?'Tied with strict':Math.abs(delta)+' clock'+(Math.abs(delta)===1?'':'s')+(delta>0?' later':' earlier')+' than strict';
    label(26,339,'Recycle   /   '+result,18,delta>0?'#ffce88':'#63e0ca');
    label(891,339,peak>depth?'Reference would overflow at this depth':'Reference fits at this depth',15,'#bcdae6','end');
    get('creditChart').innerHTML=svg+'</svg>';
    const count=k=>data.totals['recycle '+depth+' '+k]||0;
    get('creditSummary').textContent=(which===0&&depth===1?
        'Recycle issues an extra write at clock 29, just before reset. '+(mode?
        'The replacement starts its delay sequence from the first operation. ':
        'That extra write shifts all later request IDs. '):'')+
      'Across 450 settings at this depth, recycling finished earlier in '+count('faster')+
      ', tied in '+count('tie')+' and finished later in '+count('slower')+'.';
  }
  controls.forEach(node=>node.onchange=render);
  render();
})();
