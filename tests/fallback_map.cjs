// Minimal DOM for map behavior. No layout or browser rendering assertions.
const fs=require('node:fs'),vm=require('node:vm'),assert=require('node:assert/strict');
const html=fs.readFileSync('fallback-map.html','utf8');
function element(){
  return {style:{},children:[],appendChild(el){this.children.push(el)},
    replaceChildren(){this.children=[]},focus(){this.focused=true},
    setAttribute(prop,value){this[prop]=value}};
}
const nodes=Object.fromEntries([...html.matchAll(/ id="([\w-]+)"/g)].map(m=>[m[1],element()]));
nodes.data.textContent=html.split('id="data">')[1].split('</script>')[0];
const ctx=vm.createContext({document:{getElementById:id=>nodes[id],createElement:element}});
vm.runInContext(html.split('<script>')[1].split('</script>')[0],ctx);
const data=JSON.parse(nodes.data.textContent),buttons=nodes.grid.children.filter(el=>el.onclick);
assert.equal(buttons.length,276);
assert.equal(nodes.plan.textContent,'20 / 47 / 55');
assert.equal(nodes.count.textContent,'15 of 276 plans pass');
nodes.old.onclick();
assert.match(nodes.summary.textContent,/1658 clocks/);
buttons.find(el=>el.tabIndex===0).onkeydown({key:'ArrowRight',preventDefault(){}});
assert.equal(nodes.plan.textContent,'20 / 40 / 52');
assert.ok(buttons.some(el=>el.focused));
nodes.guard.onclick();
assert.match(nodes.summary.textContent,/7 of 7.*1570 clocks/);
for(const cap of [1569,1570]){
  (cap===1569?nodes.low:nodes.high).onclick();
  let count=0,i=0;
  for(let y=40;y<=62;y++)for(let z=y+1;z<=63;z++,i++){
    const cell=buttons[i];
    cell.onclick();
    assert.equal(cell.style.gridColumn,z-39);
    assert.equal(cell.style.gridRow,y-38);
    assert.equal(nodes.plan.textContent,'20 / '+y+' / '+z);
    assert.equal(nodes.rows.children.length,7);
    let peak=0,pass=0;
    for(const [j,[a,b,ideal,loss]] of data.entries()){
      const row=nodes.rows.children[j].children;
      assert.deepEqual(row.map(el=>el.textContent),[a+' → '+b,ideal,ideal+loss[i],loss[i]]);
      assert.equal(row[3].className,loss[i]<=cap?'pass':'fail');
      pass+=Number(loss[i]<=cap);
      peak=Math.max(peak,loss[i]);
    }
    assert.equal(nodes.summary.textContent,pass+' of 7 within budget. Peak excess is '+peak+' clocks.');
    assert.equal(cell.style.background,peak<=cap?'#087568':peak-cap<100?'#f7d4a8':'#c75c39');
    count+=Number(pass===7);
  }
  assert.equal(count,cap===1569?0:15);
  assert.equal(nodes.count.textContent,count+' of 276 plans pass');
}
console.log('276 pause pairs at both budgets, 3864 table rows, presets and keyboard passed');
