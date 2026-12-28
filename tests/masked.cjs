const fs=require('node:fs'),vm=require('node:vm'),assert=require('node:assert/strict');
function element(){
  return {children:[],appendChild(el){this.children.push(el)},setAttribute(k,v){this[k]=v}};
}
const path=process.argv[2]||'masked.html';
const html=fs.readFileSync(path,'utf8');
if(process.argv[2]) assert.ok(!html.includes('<script src='));
const nodes={};
for(const [,id] of html.matchAll(/ id="(\w+)"/g)){
  assert.ok(!nodes[id]);
  nodes[id]=element();
}
nodes.views.children=Array.from(html.match(/id="views">(.*?)<\/div>/)[1].matchAll(/<button>/g),element);
const ctx=vm.createContext({document:{getElementById:id=>nodes[id],createElement:element}});
for(const [,src,code] of html.matchAll(/<script(?: src="([^"]+)")?>([\s\S]*?)<\/script>/g))
  vm.runInContext(src?fs.readFileSync(src,'utf8'):code,ctx);
const data=vm.runInContext('maskedStudy',ctx);
assert.equal(nodes.views.children.length,3);
assert.match(nodes.time.textContent,/local clock 2 · replay 34 · stream 100/);
assert.match(nodes.info.textContent,/reference -252 · observed 260 · difference \+512/);
nodes.next.onclick();
assert.match(nodes.time.textContent,/Hold.*101/);
nodes.prev.onclick();
assert.equal(nodes.seek.value,2);
let samples=0;
data.variants.forEach(({trial},i)=>{
  nodes.views.children[i].onclick();
  assert.equal(nodes.views.children[i]['aria-pressed'],'true');
  assert.equal(nodes.seek.value,trial.first.clock);
  trial.frames.forEach((f,t)=>{
    nodes.seek.oninput({target:{value:String(t)}});
    if(i===0 && t) assert.ok(nodes.time.textContent.endsWith('stream '+data.absolute[t]));
    nodes.mesh.children.forEach((b,p)=>{
      assert.equal(b.disabled,![0,1,3,4].includes(p));
      if(b.disabled) return;
      b.onclick();
      const ref=f[3][p][4], obs=(f[4][p]||f[3][p])[4];
      assert.equal(nodes.info.textContent,'PE ('+Math.floor(p/3)+','+(p%3)+') · reference '+ref+
                   ' · observed '+obs+' · difference '+(obs>ref?'+':'')+(obs-ref));
      assert.ok(!/NaN|Infinity/.test(nodes.chart.innerHTML));
      assert.equal(b['aria-pressed'],'true');
      samples++;
    });
  });
  nodes.last.onclick();
  nodes.next.onclick();
  assert.equal(nodes.seek.value,trial.frames.length-1);
  assert.equal(nodes.mesh.children.filter(b=>b.className==='bad').length,i===1?3:0);
  nodes.first.onclick();
  assert.equal(nodes.seek.value,trial.first.clock);
});
assert.equal(samples,100);
nodes.pair.onclick();
assert.match(nodes.verdict.textContent,/false pass/);
nodes.three.onclick();
assert.match(nodes.verdict.textContent,/shortest/);
nodes.all.onclick();
assert.ok(nodes.terms.children[1].disabled);
for(let m=0;m<512;m++){
  if(!(m&2))continue;
  nodes.terms.children.forEach((el,k)=>{
    if((el['aria-pressed']==='true')!==!!(m&(1<<k))) el.onclick();
  });
  const values=Array.from(nodes.errors.innerHTML.matchAll(/&nbsp; ([+-]?\d+)<\/div>/g),x=>Number(x[1]));
  assert.deepEqual(values,Array.from(data.residuals[m]));
  assert.equal(nodes.verdict.className,values.some(Boolean)?'bad':'');
}
console.log('Verified 100 active PE selections and all 256 subset outcomes');
