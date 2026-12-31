// Run the actual offline script with minimal DOM methods. No layout claims.
const assert=require('node:assert/strict'),fs=require('node:fs'),vm=require('node:vm');
const html=fs.readFileSync('window-pair.html','utf8');
function element(){
  return {children:[],appendChild(el){this.children.push(el)},replaceChildren(){this.children=[]},
    setAttribute(k,v){this[k]=v}};
}
const nodes=Object.fromEntries([...html.matchAll(/ id="([\w-]+)"/g)].map(m=>[m[1],element()]));
nodes.data.textContent=html.split('id="data">')[1].split('</script>')[0];
nodes.job.value=39;nodes.budget.value=1570;nodes.noise.value='0';nodes.enabled.checked=true;
const ctx=vm.createContext({document:{getElementById:id=>nodes[id],createElement:element}});
vm.runInContext(html.split('<script>')[1].split('</script>')[0],ctx);
const [a,b]=JSON.parse(nodes.data.textContent);
assert.deepEqual([...ctx.draw()],[149,1344,866,1288,668]);
assert.match(nodes.outcome.textContent,/198 additional/);
for(let j=1;j<=39;j++){
  nodes.job.value=j;nodes.job.oninput();
  assert.equal(nodes.step.textContent,String(j));
  assert.ok(Number.isFinite(nodes.point.cy));
  assert.equal(nodes.times.textContent.split(' = ')[1],(a.elapsed[j-1]-b.elapsed[j-1]).toLocaleString('en-US'));
}
for(const [k,n] of [['start',6],['stop',35],['end',39]]){
  nodes[k].onclick();assert.equal(nodes.step.textContent,String(n));
}
for(const [k,n] of [['tight',1288],['loose',1714],['target',1570]]){
  nodes[k].onclick();assert.equal(nodes.budget.value,n);
}
for(let n=1288;n<=1714;n+=2){
  nodes.budget.value=n;
  const costs=b.loss.filter((_,i)=>a.loss[i]<=n);
  for(const on of [true,false])for(const error of ['-2','-1','0','1','2','missing']){
    nodes.enabled.checked=on;nodes.noise.value=error;
    const [count,x,y,left,right]=nodes.budget.oninput();
    assert.equal(count,costs.length);
    assert.equal(y,Math.min(...costs));
    assert.equal(x,Math.min(...a.loss.filter((_,i)=>b.loss[i]===y)));
    const active=on && error!=='missing';
    assert.equal(left,active?1288:1714);assert.equal(right,668);
    assert.equal(nodes.rows.children.length,2);
    assert.equal(nodes.rows.children[0].children[3].textContent,active?'20 / 43 / 57':'20 / 40 / 51');
    assert.equal(nodes.rows.children[1].children[3].textContent,'20 / 40 / 51');
  }
}
console.log('39 trace positions and 2568 budget, sensor and error combinations passed');
