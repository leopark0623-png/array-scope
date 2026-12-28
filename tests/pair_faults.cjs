const fs=require('node:fs'),vm=require('node:vm'),assert=require('node:assert/strict');
function element(){
  return {children:[],appendChild(node){this.children.push(node)},
          setAttribute(name,value){this[name]=value}};
}
const html=fs.readFileSync(process.argv[2]||'pair-faults.html','utf8');
if(process.argv[2]) assert.ok(!html.includes('<script src='));
const nodes={};
for(const [,id] of html.matchAll(/ id="(\w+)"/g)){
  assert.ok(!nodes[id]);
  nodes[id]=element();
}
nodes.time.value=html.match(/id="time"[^>]+value="(\d+)"/)[1];
const ctx=vm.createContext({document:{getElementById:key=>nodes[key],createElement:element}});
for(const [,src,code] of html.matchAll(/<script(?: src="([^"]+)")?>([\s\S]*?)<\/script>/g))
  vm.runInContext(src?fs.readFileSync(src,'utf8'):code,ctx);
const data=vm.runInContext('pairData',ctx);
assert.equal(nodes.cases.children.length,5);
assert.equal(nodes.cells.children.length,4);
assert.equal(nodes.options2.textContent,'Cell 1  or  Cells 0 + 2');
assert.equal(nodes.options3.textContent,'Cells 0 + 2');
let total=0;
for(const [j,preset] of nodes.cases.children.entries()){
  preset.onclick();
  assert.match(nodes.note.textContent,[/eliminate/,/expose/,/identical/,/false/,/vanish/][j]);
  const values=data.cases[j].products;
  for(let mask=0;mask<16;mask++){
    for(const [i,b] of nodes.cells.children.entries()){
      if(b['aria-pressed']!==String(Boolean(mask>>i&1))) b.onclick();
    }
    for(let t=0;t<10;t++){
      nodes.time.value=String(t);
      nodes.time.oninput();
      if(t===6) assert.match(nodes.clock.textContent,/Hold/);
      const diff=[0,0,0];
      for(const [i,b] of nodes.cells.children.entries()){
        const x=t>=5?values[i]:0;
        const missing=mask>>i&1;
        assert.equal(Number(b.children[1].textContent),missing?0:x);
        if(missing) for(let d=0;d<3;d++) diff[d]+=x*i**d;
      }
      for(const n of [2,3]){
        assert.equal(nodes['res'+n].textContent,'Difference  ('+diff.slice(0,n).join(', ')+')');
        const hits=[];
        for(const a of [0,1,2,3]){
          for(let b=a;b<4;b++){
            const cells=b===a?[a]:[a,b];
            if(diff.slice(0,n).every((x,d)=>cells.reduce((s,i)=>s+values[i]*i**d,0)===x))
              hits.push(b===a?'Cell '+a:'Cells '+a+' + '+b);
          }
        }
        if(hits.length) assert.deepEqual(nodes['options'+n].textContent.split('  or  ').sort(),hits.sort());
        else assert.equal(nodes['fit'+n].textContent,diff.slice(0,n).some(Boolean)?'No fit':'No mismatch');
      }
      total++;
    }
    nodes.jump.onclick();
    assert.match(nodes.clock.textContent,/Clock 5/);
  }
}
assert.equal(nodes.stats.children[1].children[3].textContent,'1,238');
console.log('Checked',total,'views and all candidate labels');
