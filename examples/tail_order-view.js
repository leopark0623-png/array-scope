(() => {
  const get = id => document.getElementById(id);
  const select = get('orderCase'), slider = get('orderStep');
  const policies = ['retain','first','unused'];
  const colors = {W:'#e1e9ef', R:'#ffd6a6', K:'#99e3cb', Y:'#cfc8ff'};
  const notes = [
    'The saved tail blocks a full pair. Skipping a forwarded write costs 12 extra reload bytes.',
    'At alternating delays of 1 and 11, the faster policy changes with the delay rule.',
    'Writes finish at 18, 20 and 22. Saving the first full pair avoids an 8-byte read.',
    'Same completion clocks. Saving the tail now avoids only a 4-byte read.'
  ];
  function render() {
    const index = Number(select.value), col = Number(slider.value)-1;
    const {name,delays,mask,n,runs} = tailOrder[index];
    const ref = runs[0][0].steps, w = 624/ref.length;
    const [,base,pos] = ref[col];
    const out = ['<svg xmlns="http://www.w3.org/2000/svg" width="920" height="512" viewBox="0 0 920 512" role="img" aria-label="Spill requests and local hits by delay rule" font-family="Arial,sans-serif">',
      '<rect width="920" height="512" fill="#f2f6f6"/>'];
    const rect = (x,y,width,height,color,r=0) =>
      out.push(`<rect x="${x}" y="${y}" width="${width}" height="${height}" rx="${r}" fill="${color}"/>`);
    const label = (x,y,s,size=14,color='#143740',anchor='start',weight=500) =>
      out.push(`<text x="${x}" y="${y}" font-size="${size}" fill="${color}" text-anchor="${anchor}" font-weight="${weight}">${s}</text>`);
    rect(0,0,920,80,'#102e37');
    label(18,30,name,22,'white','start',700);
    label(902,30,`1 × ${n}  ·  ${n} × 5     /     ready ${mask}`,15,'#a4e9d9','end');
    label(18,59,notes[index],16,'white');
    const descriptions = [];
    runs.forEach((group,b) => {
      const y = 107+b*177;
      label(18,y,b?'SERIAL':'LOGICAL',14,'#00635b','start',700);
      label(804,y,'Read B',14,'#385a65','end');
      label(894,y,'Clocks',14,'#385a65','end');
      rect(103+col*w,y+7,w,136,'#123d49',6);
      ref.forEach(([,k,p],i) => label(103+(i+.5)*w,y,i+1,14,'#385a65','middle'));
      group.forEach(({steps,reads,clocks},i) => {
        const yy = y+10+i*44;
        label(18,yy+25,policies[i],17,'#163744','start',700);
        label(804,yy+25,reads,18,'#163744','end',700);
        label(894,yy+25,clocks,18,'#163744','end',700);
        steps.forEach(([op,k,p,t,id,d,r,writer],j) => {
          const x = 103+j*w;
          rect(x+3,yy,w-6,41,colors[op],4);
          label(x+w/2,yy+17,op,15,'#102e37','middle',700);
          label(x+w/2,yy+34,d??'–',14,'#133443','middle');
          if (j===col) {
            const origin = op==='W'?'write':`${op} from W${writer}`;
            const detail = id===null?'local':`tag ${id}, delay ${d}, return ${r}`;
            descriptions.push(`${policies[i]} · ${origin} at ${t} (${detail})`);
          }
        });
      });
    });
    label(18,457,'W write  ·  R reload  ·  K saved copy  ·  Y forward   |   Each number below a letter is a delay in clocks.',15);
    label(18,489,`Column ${col+1}    ·    K offset ${base}    ·    Output ${pos===4?'4':pos+'–'+(pos+1)}    ·    ${pos===4?4:8} bytes`,16,'#00635b','start',700);
    label(900,489,'Delay pattern   '+delays.join('  '),14,'#385a65','end');
    get('orderPlot').innerHTML = out.join('')+'</svg>';
    get('orderInfo').textContent = 'Logical — '+descriptions.slice(0,3).join(' / ')+'. Serial — '+descriptions.slice(3).join(' / ')+'.';
  }
  function choose(index) {
    select.value = String(index);
    slider.max = String(tailOrder[index].runs[0][0].steps.length);
    slider.value = String([8,7,1,3][index]);
    render();
  }
  select.innerHTML = tailOrder.map((c,i)=>`<option value="${i}">${c.name}</option>`).join('');
  slider.oninput = render;
  select.onchange = () => choose(Number(select.value));
  get('orderFlip').onclick = () => choose(1);
  get('orderTail').onclick = () => choose(3);
  choose(0);
})();
