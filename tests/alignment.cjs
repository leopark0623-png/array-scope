const fs=require('node:fs'),vm=require('node:vm'),assert=require('node:assert/strict');
const html=fs.readFileSync('alignment.html','utf8'),ui={};
for(const [,id] of html.matchAll(/ id="([a-z]+)"/g))ui[id]={};
ui.mask.value=2;
ui.limit.value=482;
for(const field of [ui.map,ui.cards]){
  field.querySelectorAll=()=>field.buttons;
  Object.defineProperty(field,'innerHTML',{
    set(s){this.s=s;this.buttons=Array.from(s.matchAll(/<button /g),()=>({focus(){}}));},
    get(){return this.s;}
  });
}
const ctx=vm.createContext({document:{getElementById:id=>ui[id]}});
vm.runInContext(fs.readFileSync('examples/alignment.js','utf8'),ctx);
vm.runInContext(html.split('<script>')[1].split('</script>')[0],ctx);
const studies=vm.runInContext('alignments',ctx);
assert.equal(ui.key.textContent,'Start 0 / 1 / 1');
assert.match(ui.note.textContent,/481 and commits at 483. 2 clocks late/);
let count=0;
for(const [index,s] of studies.entries()){
  ui.mask.value=index;
  ui.mask.onchange();
  assert.equal(ui.map.buttons.length,12*s.commit.length);
  for(const [j,p] of s.policies.entries()){
    ui.cards.buttons[j].onclick();
    const worst=[[476,473,473],[479,478,478],[484,483,482]][index][j];
    assert.equal(Math.max(...p.runs.map(t=>t[3])),worst);
    assert.ok(ui.status.textContent.endsWith('Over all starts: '+worst+'.'));
    for(let limit=460;limit<=485;limit++){
      ui.limit.value=limit;
      ui.limit.oninput();
      assert.equal((ui.map.innerHTML.match(/class="late/g)||[]).length,p.runs.filter(t=>t[3]>limit).length);
      assert.equal((ui.map.innerHTML.match(/ dot"/g)||[]).length,s.period);
    }
    for(let i=0;i<s.cases.length;i++){
      ui.map.buttons[i].onclick();
      const key=[i%6,Math.floor(i/6)%2,Math.floor(i/12)];
      assert.equal(ui.key.textContent,'Start '+key.join(' / '));
      assert.equal((ui.map.innerHTML.match(/aria-pressed="true"/g)||[]).length,1);
      const position=s.cases.findIndex(c=>c.key.join()==key.join());
      const runs=s.policies.map(q=>q.runs[position]);
      const last=Math.max(...runs.map(t=>t[3]))-1;
      const cells=Array.from(ui.window.innerHTML.matchAll(/<b[^>]*>(.)<\/b>/g),m=>m[1]);
      assert.equal(cells.length,60);
      for(let t=last-14;t<=last;t++){
        const slot=t-last+14,ready=s.commit[(t+key[2])%s.commit.length];
        assert.equal(cells[slot],ready);
        runs.forEach(([first,reset,offer,total],n)=>{
          assert.ok(first<reset&&reset<offer&&offer<total&&total>last-14);
          assert.equal(s.commit[(first+key[2])%s.commit.length],'1');
          assert.equal(cells[slot+15*(n+1)],t<offer?'·':t>=total?'-':ready==='1'?'Y':'H');
          if(t===total-1)assert.equal(ready,'1');
          if(t>=offer&&t<total-1)assert.equal(ready,'0');
        });
      }
      count++;
    }
    ui.worst.onclick();
    assert.ok(ui.note.textContent.includes('commits at '+(worst-1)+'.'));
  }
}
console.log('Verified',count,'policy/start selections, 26 deadlines and all commit windows');
