// Exercise the viewer logic without a renderer.
const assert=require('node:assert/strict'),fs=require('node:fs'),vm=require('node:vm');
const html=fs.readFileSync('retry-swaps.html','utf8');
function element(){
  return {children:[],setAttribute(k,v){this[k]=v},appendChild(el){this.children.push(el)}};
}
const ui=Object.fromEntries([...html.matchAll(/\bid="(\w+)"/g)].map(x=>[x[1],element()]));
ui.catalog.textContent=html.split('id="catalog">')[1].split('</script>')[0];
const model=vm.runInNewContext(html.split('<script>')[1].split('</script>')[0]+
  '\n;({rows,codes,diagnose})',{document:{createElement:element,getElementById:id=>ui[id]}});
function check(truth,raw,word,policy){
  assert.equal(ui.truth.textContent,truth);
  assert.equal(ui.raw.textContent,raw);
  assert.equal(ui.word.textContent,word);
  assert.deepEqual([...ui.outcomes.innerHTML.matchAll(/<td class="\w*">([^<]+)/g)].map(x=>x[1]),policy);
  assert.equal(ui.slots.children.filter(x=>x.class==='kept').length,5);
  assert.equal(ui.slots.children.filter(x=>x['aria-pressed']==='true').length,2);
}
const r='Reject';
check('#4','None','Changed',['None','None',r,r,r]);
ui.original.onclick();
check('None','#8','Changed',['#8',r,r,r,r]);
ui.absent.onclick();
check('None','Unknown','Changed',['Unknown','Unknown','Unknown',r,r]);
ui.hidden.onclick();
assert.equal(ui.word.textContent,'Unchanged');
assert.match(ui.outcomes.innerHTML,/Unique IDs.*Reject/);
const slots=ui.slots.children;
slots[0].onclick();slots[0].onclick();
assert.equal(ui.pair.textContent,'Swap #3 and #6');
slots[14].onclick();slots[0].onclick();
assert.equal(ui.pair.textContent,'Swap #1 and #15');
assert.match(slots[0]['aria-label'],/source 15,/);
ui.stall.onclick();
for(const mode of ['1','10']){
  let wrong=0,changed=0,total=0,escaped=0;
  ui.ready.value=mode;
  model.rows[mode].forEach((row,index)=>{
    ui.phase.value=index%64;ui.delay.value=25+Math.floor(index/64);
    for(let side=0;side<=1;side++){
      ui.side.value=side;
      ui.phase.oninput();
      for(let a=0;a<14;a++)for(let b=a+1;b<15;b++){
        const result=model.diagnose(mode,row,side,a,b);
        total++;
        if(result.raw!==undefined && result.raw!==result.truth){
          wrong++;
          if(model.codes[2][a]===model.codes[2][b])escaped++;
        }
        if(result.changed){
          changed++;
          assert.notEqual(model.codes[3][a],model.codes[3][b]);
        }
      }
    }
  });
  assert.equal(total,537600);
  assert.equal(wrong,mode==='1'?5379:138);
  assert.equal(changed,mode==='1'?303905:291878);
  assert.equal(escaped,0);
  console.log('READY',mode,'viewer checks',total,'wrong unguarded',wrong,'changed',changed);
}
