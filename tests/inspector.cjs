// Minimal DOM adapter for exercising the inspector under Node. No layout engine.
const assert = require("node:assert/strict");
const fs = require("node:fs");
const html=fs.readFileSync("index.html","utf8");
const elements={};
class Element {
 constructor(id) {
  this.id=id;
  this.dataset={};
  this.children=[];
  this.classList={add(){},remove(){},toggle(){}};
  this.style={setProperty(){}};
  this.parts={};
  this.attrs={};
  if(id) elements[id]=this;
 }
 setAttribute(k,v){this.attrs[k]=v}
 querySelector(s){return this.parts[s]||=new Element()}
 querySelectorAll(s){return this.children}
 add(o){ if (!this.value) this.value=o.value; }
 set innerHTML(s){
  this.content=s;
  this.children=[];
  for(const [,id] of s.matchAll(/id="([^"]+)"/g))new Element(id);
  for(const [,k,v] of s.matchAll(/data-(pe|tile|order)="([^"]+)"/g)){
    const el=new Element();el.dataset[k]=v;
    this.children.push(el);
  }
 }
 closest(k){return k==="button"?this:null}
}
for(const [,id] of html.matchAll(/id="([^"]+)"/g))new Element(id);
global.window=global;
global.document={getElementById(i){assert.ok(elements[i],i);return elements[i]},addEventListener(){}};
global.Option=class{ constructor(v){this.value=v;} };
const E=elements;
E.speed.value="4";
E.order.innerHTML=html.replaceAll("id=","z=");
E.capacity.value="2";
for(const file of fs.readdirSync("examples").filter(f=>/^runs-.*\.js$/.test(f)).sort()){
 require(process.cwd()+"/examples/"+file);
}
assert.equal(global.ARRAYSCOPE_RUNS.length,32);
require(process.cwd()+"/inspector.js");
assert.equal(E.coord.textContent,"PE [1, 1]");
let count=0;
for(const r of global.ARRAYSCOPE_RUNS){
 E.capacity.value=String(r.cache); E.capacity.onchange();
 E.shape.value=r.m+" × "+r.k+"  ·  "+r.k+" × "+r.n;
 E.shape.onchange();
 if(E.stalls.attrs["aria-checked"]!==String(r.stalls))E.stalls.onclick();
 E.app.onclick({target:E.order.children.find(v=>v.dataset.order===r.order)});
 assert.equal(+E.seek.max+1,r.trace.length);
 for(const t of E.map.children){
  E.app.onclick({target:t});
  assert.equal(r.trace[E.tick.textContent].tile,+t.dataset.tile);
 }
 for(const f of r.trace){
   E.seek.oninput({target:{value:f.cycle}});
   assert.equal(+E.tick.textContent,f.cycle);
   assert.equal(parseInt(E.active.textContent),f.cells.filter(Boolean).length);
   for(let i=0;i<f.cells.length;i++){
    if(!f.cells[i])continue;
    const b=E.board.children[i];
    assert.equal(b.disabled,false);
    assert.equal(b.querySelector(".sum").textContent.replace("−","-"),String(f.cells[i][3]));
    E.app.onclick({target:b});
    assert.equal(E.depth.textContent,(f.cells[i][0]+1)+" / "+r.k+" MACs");count++;
   }
 }
 E.next.onclick();
 assert.equal(E.tick.textContent,r.trace.length-1);
 E.prev.onclick();assert.equal(E.tick.textContent,r.trace.length-2);
}
console.log("checked",count,"PE probes in all 32 runs");
