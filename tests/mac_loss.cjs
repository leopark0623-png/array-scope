const fs=require('node:fs'),vm=require('node:vm'),assert=require('node:assert/strict');
function element(){
  return {children:[],style:{},replaceChildren(){this.children=[]},
          appendChild(node){this.children.push(node)},setAttribute(name,value){this[name]=value}};
}
const html=fs.readFileSync(process.argv[2]||'mac-loss.html','utf8');
if(process.argv[2]) assert.ok(!html.includes('<script src='));
const nodes={};
for(const [,id] of html.matchAll(/ id="(\w+)"/g)){
  assert.ok(!nodes[id]);
  nodes[id]=element();
}
const ctx=vm.createContext({document:{getElementById:key=>nodes[key],createElement:element}});
for(const [,src,code] of html.matchAll(/<script(?: src="([^"]+)")?>([\s\S]*?)<\/script>/g))
  vm.runInContext(src?fs.readFileSync(src,'utf8'):code,ctx);
const data=vm.runInContext('macStudy',ctx);
assert.match(nodes.detail.textContent,/other monitored cells keep/);
assert.equal(nodes.choices.children.length,5);
let tested=0;
const word=id=>parseInt(nodes[id].children.slice(1).map(x=>x.textContent).join(''),2);
for(const [j,button] of nodes.choices.children.entries()){
  button.onclick();
  const {h,w,p,records}=data[j];
  assert.equal(nodes.grid.children.length,h*w);
  for(const [i,f] of records.entries()){
    nodes.trial.value=String(i);
    nodes.trial.oninput();
    assert.equal(nodes.grid.children.filter(e=>e.className==='live').length,f.active);
    assert.equal(nodes.grid.children[f.r*w+f.c]['aria-pressed'],'true');
    for(const mode of ['sum','mac']){
      nodes[mode].onclick();
      assert.equal(word('original'),f.expected);
      assert.equal(word('recorded'),mode==='sum'?f.expected:f.observed);
      assert.equal(word('delta'),mode==='sum'?0:256+f.r*p+f.c);
      assert.ok(nodes.numeric.textContent.endsWith('observed '+f.prior));
      if(mode==='sum') assert.match(nodes.guard.textContent,/accept/);
      else assert.ok(nodes.verdict.textContent.endsWith('('+f.r+', '+f.c+')'));
      tested++;
    }
  }
  nodes.next.onclick();
  assert.equal(nodes.next.disabled,true);
  nodes.prev.onclick();
  assert.equal(nodes.trial.value,records.length-2);
  for(let cell=0;cell<h*w;cell++){
    nodes.grid.children[cell].onclick();
    assert.equal(nodes.grid.children[cell]['aria-pressed'],'true');
  }
}
assert.equal(tested,342);
assert.deepEqual(nodes.totals.children[0].children.slice(1).map(x=>Number(x.textContent)),
                 [4523,40,11,2306,4523]);
for(const [i,pattern] of [/Detected/,/False location/,/cancel completely/].entries()){
  nodes.multiple.children[i].onclick();
  assert.match(nodes.collision.textContent,pattern);
}
console.log('Checked 342 individual views, 3 simultaneous faults and aggregate results');
