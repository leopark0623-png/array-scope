// Python audits data against simulation. Here we check the interactive view
// and the exact integer boundaries for every selectable timing mixture.
const assert=require('node:assert/strict'), vm=require('node:vm');
const page=require('node:fs').readFileSync('phase-setup.html','utf8');
const ui=Object.fromEntries([...page.matchAll(/\bid="(\w+)"/g)].map(m=>[m[1],{}]));
ui.data.textContent=page.split('<script id="data" type="application/json">')[1].split('</script>')[0];
const data=JSON.parse(ui.data.textContent);
for(const [k,v] of Object.entries({panel:'phase',lag:'both',share:200,method:'scan',
                                   ref:'wait',state:'moving',cost:8}))ui[k].value=String(v);
vm.runInNewContext(page.split('<script>')[1].split('</script>')[0],{document:{getElementById:id=>ui[id]}});
assert.match(ui.pay.textContent,/job 9467,/);
assert.match(ui.why.textContent,/40 clocks earlier.*933.*ties/);
for(const state of ['moving','fixed']){
  ui.state.value=state; ui.state.oninput();
  data.curve[state].forEach(([g,w,p,t],i)=>{
    ui.cost.value=String(i); ui.cost.oninput();
    assert.ok(ui.rows.innerHTML.endsWith('<tr><th>'+i+'</th><td>'+g+'</td><td>'+w+'</td><td>'+p+
      '</td><td>'+(t<0?'None':t)+'</td></tr>'));
    assert.doesNotMatch(ui.graph.innerHTML,/undefined|NaN|Infinity/);
    assert.match(ui.graph.innerHTML,/<circle /);
  });
}
let checks=0;
for(const panel of ['directed','phase']){
  ui.panel.value=panel; ui.panel.oninput(); ui.reset.onclick();
  assert.equal(+ui.share.value,panel==='directed'?240:200);
  for(const lag of ['both','0','1'])for(const ref of ['guarded','wait'])for(const method of ['scan','load']){
    for(const [k,v] of Object.entries({lag,ref,method})){ui[k].value=v; ui[k].oninput()}
    for(let q=0;q<=300;q++){
      ui.share.value=String(q); ui.share.oninput();
      const msg=ui.pay.textContent;
      // Scale fixed observations to the same population as moving ones.
      let first=0,repeat=0;
      for(const [k,r] of Object.entries(data.groups)){
        const [group,delay,kind]=k.split('-');
        if(group!==panel || (lag!=='both' && lag!==delay))continue;
        const weight=kind==='fixed'?(300-q)*(panel==='phase'?2:4):q;
        const baseline=ref==='wait'?0:r.guarded;
        first+=weight*(r[method+'_saved']-baseline);
        repeat+=weight*(r.warm-baseline);
      }
      const win=n=>first+(n-1)*repeat>0;
      const n=Number(msg.match(/job (\d+)/)?.[1]);
      if(msg.startsWith('Ahead only')){
        assert.ok(win(1)&&win(n)&&!win(n+1));
      }else if(msg.startsWith('Ahead from')){
        assert.ok(repeat>=0 && win(n) && (n===1||!win(n-1)));
      }else{
        assert.match(msg,/No strict gain/);
        assert.ok(!win(1)&&repeat<=0);
      }
      checks++;
    }
  }
}
console.log('Checked 130 launch points and '+checks+' reuse boundaries');
