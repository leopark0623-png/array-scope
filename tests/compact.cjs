const fs=require('node:fs'),vm=require('node:vm'),assert=require('node:assert/strict');
function element(){
  return {children:[],appendChild(node){this.children.push(node)},replaceChildren(){this.children=[]},
          setAttribute(name,value){this[name]=value}};
}
const html=fs.readFileSync(process.argv[2]||'compact.html','utf8');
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
assert.equal(nodes.choices.children.length,6);
assert.equal(nodes.exact0.textContent,nodes.exact1.textContent);
assert.equal(nodes.word0.textContent,'0x0f0300c04');
assert.equal(nodes.word1.textContent,'0x0c0300c04');
const terms=[[1,3,3,1,0],[1,-4,6,4,-1],[1,-4,6,-4,1]];
const trials=[[0,5,5],[0,5,10],[0,5,0],[0,5,3],[1,7,24],[2,31,0]];
let count=0;
for(const [i,button] of nodes.choices.children.entries()){
  button.onclick();
  assert.match(nodes.verdict.textContent,[/repeatability/,/different pair/,/clean/,/Reject/,/wrong/,/Five/][i]);
  const [job,a,b]=trials[i];
  for(let t=0;t<12;t++){
    nodes.time.value=String(t);
    nodes.time.oninput();
    if(t===7) assert.match(nodes.clock.textContent,/Hold/);
    if(t>=6 && job===0) assert.match(nodes.probe.textContent,b&1?/did not change/:/rerun changed/);
    for(const [j,mask] of [a,b].entries()){
      const row=terms[job].map((x,k)=>t<6||mask>>k&1?0:x);
      const sums=[0,1,2,3].map(d=>row.reduce((s,x,k)=>s+x*k**d,0));
      const fields=sums.map(x=>(x%257+257)%257);
      const packed=fields.reduce((s,x,k)=>s+(BigInt(x)<<BigInt(9*k)),0n);
      assert.equal(nodes['fields'+j].textContent,'Residues · '+fields.join(' / '));
      assert.equal(nodes['word'+j].textContent,'0x'+packed.toString(16).padStart(9,'0'));
      assert.equal(nodes['exact'+j].textContent,'Three sums · '+sums.slice(0,3).join(' / '));
      const ids=t<6||!mask||job===2?[]:job===1?[3,4]:[0,1,2,3].filter(k=>mask>>k&1);
      assert.equal(nodes['fit'+j].textContent,ids.length?'Candidate at clock 6 · '+ids.join(' + '):'No mismatch');
      const cells=nodes['cells'+j].children;
      assert.deepEqual(cells.map(x=>x.children[0].textContent),row);
      cells.forEach((cell,k)=>assert.equal(cell.className==='miss',Boolean(t>=6&&(mask>>k&1))));
    }
    count++;
  }
  nodes.jump.onclick();
  assert.match(nodes.clock.textContent,/Clock 6/);
}
assert.deepEqual(nodes.stats.children.map(row=>row.children[2].textContent),['32,640','31,402','32,576']);
console.log('Verified',count,'two-run views including changed, absent and hidden faults');
