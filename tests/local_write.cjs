const fs=require('node:fs'),vm=require('node:vm'),assert=require('node:assert/strict');
const html=fs.readFileSync('local-write.html','utf8'), nodes={};
class Node {
  set innerHTML(s){
    this.content=s;
    this.children=Array.from(s.matchAll(/<button ([^>]+)>/g),m=>({
      disabled:m[1].includes('disabled'),selected:m[1].includes('aria-pressed="true"')
    }));
  }
  get innerHTML(){return this.content;}
}
for(const [,id] of html.matchAll(/ id="(\w+)"/g)){
  assert(!nodes[id]);
  nodes[id]=new Node();
}
const ctx=vm.createContext({document:{getElementById:id=>nodes[id]}});
vm.runInContext(fs.readFileSync(html.match(/<script src="([^"]+)"/)[1],'utf8'),ctx);
vm.runInContext(html.split('<script>')[1].split('</script>')[0],ctx);
const data=JSON.parse(JSON.stringify(vm.runInContext('writeData',ctx)));
const {records,labels,clean,control}=data;
assert.equal(records.length,322);
assert.equal(nodes.delta.textContent,'00011');
assert(nodes.four.textContent.includes('(1,1)'));
nodes.single.onclick();
assert.equal(nodes.delta.textContent,'10011');
nodes.alias.onclick();
nodes.mesh.children[0].onclick();
assert.equal(nodes.delta.textContent,'10010');
nodes.mesh.children[0].onclick();
assert.equal(nodes.delta.textContent,'00011');
nodes.many.onclick();
assert.equal(nodes.five.textContent,'Double delay · 4 candidates');
const schedules=new Set();
let aliases=0,optimized=0,unique=0;
for(let n=0;n<records.length;n++){
  nodes.pick.value=n+1;
  nodes.pick.oninput();
  const row=records[n], t=row[0], cells=row.slice(1,-1), step=control.slice(0,t).split('1').length-2;
  const d=cells.reduce((v,z)=>v^labels[z],0);
  assert.equal(d,row.at(-1));
  assert.equal(+('0b'+nodes.observed.textContent),clean[t]^d);
  assert.equal(nodes.mesh.children.length,16);
  assert.equal(nodes.timing.children.length,14);
  const selected=[];
  nodes.mesh.children.forEach((b,z)=>{
    const q=step-Math.floor(z/4)-z%4;
    assert.equal(b.disabled,q<0||q>=4);
    if(b.selected)selected.push(z);
  });
  assert.deepEqual(selected,cells);
  const candidates=records.filter(r=>r[0]===t&&r.at(-1)===d);
  assert.equal(nodes.pairs.innerHTML.split('<li ').length-1,candidates.length);
  assert.equal(nodes.pairs.innerHTML.split('class="hit"').length,2);
  const alt=cells.reduce((v,z)=>v^data.best4.labels[z],0);
  assert.equal(nodes.best.textContent.slice(0,4),alt.toString(2).padStart(4,'0'));
  if(cells.length===2){
    if(nodes.best.textContent.includes('Fits a single'))optimized++;
    if(nodes.four.textContent.includes('Fits a single'))aliases++;
    if(candidates.length===1)unique++;
  }
  schedules.add([t,...cells].join());
}
assert.equal(schedules.size,322);
assert.equal(aliases,165);
assert.equal(unique,15);
assert.equal(optimized,144);
for(let i=0;i<control.length;i++){
  const b=nodes.timing.children[i];
  assert.equal(b.disabled, control[i]==='0');
  if(!b.disabled){
    b.onclick();
    assert(nodes.timing.children[i].selected);
  }
}
console.log('322 cases, 14 clock buttons, cell selection, aliases and pair lists verified');
