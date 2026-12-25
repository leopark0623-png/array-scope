(() => {
  const get = id => document.getElementById(id);
  const picker = get('wideCase'), mode = get('wideMode'), slider = get('wideUse');
  const fill = {R:'#ffd9a8', K:'#90e0c6', Y:'#cfc8fa'};
  const label = {R:'reload', K:'saved copy', Y:'forward'};
  function draw() {
    const example = wideCases[Number(picker.value)];
    const rows = example.modes[Number(mode.value)];
    const {mask,cols,inner,ds} = example;
    const selected = Number(slider.value)-1;
    const count = rows[0].uses.length, width = 600/count;
    const address = rows[0].uses[selected][1];
    const words = address===cols-1 ? String(address) : address+'–'+(address+1);
    const svg = ['<svg xmlns="http://www.w3.org/2000/svg" width="920" height="464" viewBox="0 0 920 464" role="img" aria-label="One spare slot, three policies" font-family="Arial,sans-serif">'];
    function box(x,y,w,h,c,r=0) {
      svg.push(`<rect x="${x}" y="${y}" width="${w}" height="${h}" fill="${c}" rx="${r}"/>`);
    }
    function text(x,y,s,size=15,c='#133744',weight=500,align='start') {
      svg.push(`<text x="${x}" y="${y}" font-size="${size}" fill="${c}" font-weight="${weight}" text-anchor="${align}">${s}</text>`);
    }
    box(0,0,920,464,'#f2f6f6');
    box(0,0,920,80,'#10343d');
    const delta = rows[2].clocks-rows[1].clocks;
    text(20,32,delta===0?'Guarded and wide tie':`Guarded uses ${Math.abs(delta)} ${delta<0?'fewer':'more'} ${Math.abs(delta)===1?'clock':'clocks'} than wide`,22,'white',700);
    text(898,32,`1 × ${inner}  ·  ${inner} × ${cols}   /   ready ${mask}`,16,'#94ead1',600,'end');
    text(20,60,(mode.value==='0'?'Logical':'Serial')+' delays   '+ds.join(' · '),15,'white');
    text(20,109,'Policy',14);
    text(796,109,'Read B',14,'#133744',600,'end');
    text(892,109,'Clocks',14,'#133744',600,'end');
    box(112+width*selected,115,width,168,'#123841',5);
    for(let j=0;j<count;j++) text(112+width*(j+.5),109,j+1,14,'#45626d',500,'middle');
    const detail = [];
    rows.forEach(({policy,reads,clocks,uses,decisions},i)=>{
      const y = 120+i*55;
      text(20,y+28,policy,17,'#123841',700);
      text(796,y+28,reads,19,'#123841',700,'end');
      text(892,y+28,clocks,19,'#123841',700,'end');
      uses.forEach(([t,pos,id,op],j)=>{
        const x = 112+width*j;
        box(x+2,y,width-4,48,fill[op],4);
        text(x+width/2,y+20,op,16,'#10343d',700,'middle');
        text(x+width/2,y+39,t,13,'#10343d',500,'middle');
      });
      const [t,,writer,op,reason,since] = uses[selected];
      detail.push(`${policy} uses W${writer} at clock ${t} (${label[op]}, ${reason} at ${since}).`);
      const changes = decisions.map(([clock,event,kind,a,b])=>kind==='upgrade'?
        `${clock} · W${b} replaces W${a}`:`${clock} · W${b} stays over W${a}`);
      if(i) {
        const extra = changes.length>3?'  +'+(changes.length-3)+' more':'';
        text(20,373+30*i,policy+'   /   '+(changes.slice(0,3).join('  |  ')||'No width-based decision')+extra,15);
        if(extra) detail.push('More decisions for '+policy+' — '+changes.slice(3).join(' / ')+'.');
      }
    });
    text(20,310,'K  saved copy     ·     Y  forward     ·     R  reload     /     Each number under a letter is the merge request clock.',15);
    text(20,347,`Merge ${selected+1} of ${count}   ·   Output ${words}   ·   ${address===cols-1?4:8} bytes`,17,'#006052',700);
    text(20,376,'Replacement decisions by clock and write ID within each run',14,'#45626d');
    get('widePlot').innerHTML = svg.join('')+'</svg>';
    get('wideInfo').textContent = detail.join(' ');
  }
  function choose(i) {
    picker.value = String(i);
    mode.value = i>=4?'1':'0';
    const rows = wideCases[i].modes[Number(mode.value)];
    slider.max = String(rows[0].uses.length);
    const diff = rows[1].uses.findIndex((u,j)=>u[3]!==rows[0].uses[j][3]);
    slider.value = String(diff<0?1:diff+1);
    draw();
  }
  picker.innerHTML = wideCases.map(({title},i)=>`<option value="${i}">${title}</option>`).join('');
  picker.onchange = () => choose(Number(picker.value));
  mode.onchange = slider.oninput = draw;
  get('wideSwap').onclick = () => choose(0);
  get('wideWait').onclick = () => choose(1);
  choose(1);
})();
